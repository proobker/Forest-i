"""Sentinel-2 change check for the forest-i pilot area. Run this on a laptop, not the Pi.

    python analysis/satellite_change.py

Gets Sentinel-2 images and the ESA WorldCover tree map from Microsoft Planetary Computer
(free, no account). For each case it picks the clearest image in two date ranges, removes
clouds, keeps only tree cover, and marks pixels where the index changed a lot.
The results are only possible changes. Someone still needs to check them.
Output goes to frontend/data/.
"""
import json
import os
import sys
import time

# make GDAL fetch only the bytes it needs from the cloud files
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MERGE_CONSECUTIVE_RANGES", "YES")
os.environ.setdefault("GDAL_HTTP_MULTIPLEX", "YES")
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "60")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "2")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import planetary_computer as pc
import pystac_client
import rasterio
from PIL import Image
from rasterio import features
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window, from_bounds as window_from_bounds
from affine import Affine

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend" / "data"
sys.path.insert(0, str(ROOT / "backend"))
import config  # noqa: E402

BBOX = config.PILOT["bbox"]                     # w, s, e, n (EPSG:4326)
RES = 0.0002                                   # about 20 m grid, so GDAL can read the 20 m overviews
W = int(round((BBOX[2] - BBOX[0]) / RES))
H = int(round((BBOX[3] - BBOX[1]) / RES))
GRID = from_bounds(*BBOX, W, H)
PIXEL_HA = (RES * 111_320) * (RES * 111_320 * np.cos(np.radians((BBOX[1] + BBOX[3]) / 2))) / 10_000
VALID_SCL = [2, 4, 5, 6, 7]                    # scene classes we keep (no cloud, shadow or snow)

SCENARIOS = [
    {
        "id": "veg_change",
        "title": "Vegetation change (post-monsoon, same season)",
        "index": "NDVI",
        "before": ("2019-10-15", "2019-12-31"),
        "after": ("2025-10-15", "2025-12-31"),
        "threshold": -0.20,  # NDVI drop
        "note": "Same season compares like with like; drops can still be harvest, landslide, river shift or residual cloud.",
    },
    {
        "id": "burn_2021",
        "title": "Fire-season burn indicator, spring 2021",
        "index": "dNBR",
        "before": ("2021-02-01", "2021-03-10"),
        "after": ("2021-04-15", "2021-05-25"),
        "threshold": 0.27,   # USGS moderate-low burn level
        "post_nbr_max": 0.1,  # burn scars have a low NBR afterwards
        "note": "2021 was a record fire season in Nepal. Spring leaf fall also lowers NBR, so we remove the forest-wide median change and need a low NBR after. Treat results as candidate burn scars.",
    },
]

catalog = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)


def pick_scene(window):
    """Find the clearest day in the date range and return all its tiles."""
    items = list(catalog.search(collections=["sentinel-2-l2a"], bbox=BBOX, datetime=f"{window[0]}/{window[1]}",
                                query={"eo:cloud_cover": {"lt": 25}}).items())
    if not items:
        raise SystemExit(f"No Sentinel-2 scenes in {window}")
    by_day = {}
    for it in items:
        by_day.setdefault(it.datetime.date(), []).append(it)
    # prefer days that cover the whole area, then the least cloud
    day = min(by_day, key=lambda d: (-len(by_day[d]), np.mean([i.properties["eo:cloud_cover"] for i in by_day[d]])))
    return day, sorted(by_day[day], key=overlap, reverse=True)


def overlap(item):
    """Rough share of our area that a tile covers, so we read the best tile first."""
    w, s_, e, n = item.bbox
    dx = max(0, min(e, BBOX[2]) - max(w, BBOX[0]))
    dy = max(0, min(n, BBOX[3]) - max(s_, BBOX[1]))
    return dx * dy


def read_to_grid(href, resampling):
    """Read just our area from a cloud image, at about our grid size, and fit it onto the grid.

    Reading a smaller size lets GDAL use the file's built-in overviews, which is much less data.
    The connection sometimes drops, so we try a few times.
    """
    for attempt in range(8):
        try:
            with rasterio.open(pc.sign(href)) as src:
                b = transform_bounds("EPSG:4326", src.crs, *BBOX, densify_pts=21)
                win = window_from_bounds(*b, transform=src.transform).round_offsets().round_lengths()
                win = win.intersection(Window(0, 0, src.width, src.height))
                src_m = abs(src.res[0]) * (111_320 if src.crs.is_geographic else 1)
                step = max(1, int(RES * 111_320 / src_m))
                shape = (max(1, int(win.height // step)), max(1, int(win.width // step)))
                a = src.read(1, window=win, out_shape=shape, resampling=resampling)
                t = src.window_transform(win) * Affine.scale(win.width / shape[1], win.height / shape[0])
                out = np.zeros((H, W), dtype=a.dtype)
                reproject(a, out, src_transform=t, src_crs=src.crs, dst_transform=GRID, dst_crs="EPSG:4326",
                          resampling=resampling, src_nodata=0, dst_nodata=0)
                return out
        except (rasterio.errors.RasterioIOError, rasterio.errors.WindowError) as e:
            if isinstance(e, rasterio.errors.WindowError):  # tile doesn't touch our area
                return np.zeros((H, W), dtype="uint16")
            print(f"    read failed ({e}), retry {attempt + 1}")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not read {href[:90]}")


def read_band(items, band, resampling=Resampling.bilinear):
    """Read one band from all tiles onto our lat/lon grid."""
    out = np.zeros((H, W), dtype="float32")
    for it in items:
        if out.all():  # area already full, no need to download more tiles
            break
        a = read_to_grid(it.assets[band].href, resampling).astype("float32")
        if band != "SCL":
            # images processed from 2022 on have 1000 added to every value, take it off
            if str(it.properties.get("s2:processing_baseline", "0")) >= "04.00":
                a = np.where(a > 0, a - 1000, 0)
            a = np.where(a > 0, a / 10_000, 0)
        fill = (out == 0) & (a != 0)
        out[fill] = a[fill]
    print(f"    {band} done")
    return out


CACHE = ROOT / "analysis" / "cache"


def load(window):
    """Download one date (or reuse the copy saved last time, the network is slow)."""
    f = CACHE / f"{BBOX}_{RES}_{window[0]}_{window[1]}.npz".replace(" ", "")
    if f.exists():
        z = np.load(f, allow_pickle=True)
        b = {k: z[k] for k in z.files}
        b["date"], b["cloud"], b["ids"] = str(b["date"]), float(b["cloud"]), list(b["ids"])
        print(f"  {window} -> {b['date']} (cached)")
        return b
    b = download(window)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(f, **b)
    return b


def download(window):
    day, items = pick_scene(window)
    print(f"  {window} -> {day} ({len(items)} tile(s), cloud {[i.properties['eo:cloud_cover'] for i in items]})")
    names = ["B02", "B03", "B04", "B08", "B12", "SCL"]
    # the network is the slow part, so read all bands at the same time
    with ThreadPoolExecutor(2) as pool:
        arrays = list(pool.map(lambda k: read_band(items, k, Resampling.nearest if k == "SCL" else Resampling.bilinear), names))
    b = dict(zip(names, arrays))
    scl = b.pop("SCL")
    b["valid"] = np.isin(scl, VALID_SCL) & (b["B04"] > 0)
    b["date"], b["ids"] = day.isoformat(), [i.id for i in items]
    b["cloud"] = round(float(np.mean([i.properties["eo:cloud_cover"] for i in items])), 1)
    return b


def ratio(a, c):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((a + c) > 0, (a - c) / (a + c), np.nan)


def tree_mask():
    f = CACHE / f"trees_{BBOX}_{RES}.npy".replace(" ", "")
    if f.exists():
        return np.load(f)
    out = download_trees()
    CACHE.mkdir(parents=True, exist_ok=True)
    np.save(f, out)
    return out


def download_trees():
    items = list(catalog.search(collections=["esa-worldcover"], bbox=BBOX).items())
    out = np.zeros((H, W), dtype="uint8")
    for it in items:
        a = read_to_grid(it.assets["map"].href, Resampling.nearest)
        out[out == 0] = a[out == 0]
    return out == 10  # WorldCover class 10 = tree cover


def truecolor_png(b, path):
    rgb = np.dstack([b["B04"], b["B03"], b["B02"]])
    rgb = np.clip(rgb / 0.25, 0, 1) ** (1 / 1.6)        # simple stretch for display only
    img = (rgb * 255).astype("uint8")
    Image.fromarray(img).save(path, quality=88, optimize=True)


def change_png(flag, magnitude, path, rgb):
    a = np.zeros((H, W, 4), dtype="uint8")
    a[flag] = [*rgb, 0]
    a[..., 3][flag] = np.clip(120 + magnitude[flag] * 300, 120, 255).astype("uint8")
    Image.fromarray(a, "RGBA").save(path, optimize=True)


def polygons(flag, magnitude, min_px):
    sieved = features.sieve(flag.astype("uint8"), size=min_px, connectivity=8)
    labels = np.zeros((H, W), dtype="int32")
    feats = []
    for i, (geom, v) in enumerate(features.shapes(sieved, mask=sieved == 1, transform=GRID, connectivity=8), 1):
        m = features.rasterize([(geom, 1)], out_shape=(H, W), transform=GRID).astype(bool)
        feats.append({"type": "Feature", "geometry": geom,
                      "properties": {"area_ha": round(float(m.sum() * PIXEL_HA), 2),
                                     "mean_change": round(float(np.nanmean(magnitude[m])), 3)}})
    feats.sort(key=lambda f: -f["properties"]["area_ha"])
    for i, f in enumerate(feats, 1):
        f["properties"]["rank"] = i
    return sieved.astype(bool), feats


def run(sc, trees):
    print(f"[{sc['id']}] {sc['title']}")
    d = OUT / sc["id"]
    d.mkdir(parents=True, exist_ok=True)
    pre, post = load(sc["before"]), load(sc["after"])
    valid = pre["valid"] & post["valid"] & trees
    if sc["index"] == "NDVI":
        i0, i1 = ratio(pre["B08"], pre["B04"]), ratio(post["B08"], post["B04"])
        delta = i1 - i0                                   # negative = loss
        flag = valid & (i0 >= 0.5) & (delta <= sc["threshold"])
        magnitude = -delta
    else:
        i0, i1 = ratio(pre["B08"], pre["B12"]), ratio(post["B08"], post["B12"])
        delta = i0 - i1                                   # dNBR, positive = possible burn
        # Leaf fall lowers NBR across the whole forest. Take off the typical (median) change
        # so we only flag places that changed much more than the rest, and that look burnt after.
        offset = float(np.nanmedian(delta[valid]))
        delta = delta - offset
        flag = valid & (delta >= sc["threshold"]) & (i1 <= sc["post_nbr_max"])
        magnitude = delta
    flag, feats = polygons(flag, magnitude, min_px=7)  # about 0.3 ha minimum patch
    truecolor_png(pre, d / "before.jpg")
    truecolor_png(post, d / "after.jpg")
    change_png(flag, magnitude, d / "change.png", (230, 40, 30) if sc["index"] == "NDVI" else (255, 120, 0))
    (d / "change.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats[:300]}))
    tv = valid.sum()
    stats = {
        "id": sc["id"], "title": sc["title"], "index": sc["index"], "threshold": sc["threshold"], "note": sc["note"],
        "bbox": BBOX, "pilot": config.PILOT["name"],
        "before": {"date": pre["date"], "scenes": pre["ids"], "cloud_pct": pre["cloud"],
                   "mean_index": round(float(np.nanmean(i0[valid])), 3)},
        "after": {"date": post["date"], "scenes": post["ids"], "cloud_pct": post["cloud"],
                  "mean_index": round(float(np.nanmean(i1[valid])), 3)},
        "tree_cover_ha": round(float(trees.sum() * PIXEL_HA)),
        "analysed_ha": round(float(tv * PIXEL_HA)),
        "flagged_ha": round(float(flag.sum() * PIXEL_HA), 1),
        "flagged_pct_of_analysed": round(float(100 * flag.sum() / max(tv, 1)), 2),
        "patches": len(feats),
        "offset": round(offset, 3) if sc["index"] == "dNBR" else None,
        "histogram": np.histogram(np.clip(delta[valid], -1, 1), bins=20, range=(-1, 1))[0].tolist(),
        "sources": ["Copernicus Sentinel-2 L2A via Microsoft Planetary Computer", "ESA WorldCover 2021 v200 (tree cover mask)"],
        "generated": date.today().isoformat(),
    }
    (d / "stats.json").write_text(json.dumps(stats, indent=1))
    print(f"  flagged {stats['flagged_ha']} ha in {stats['patches']} patch(es) of {stats['analysed_ha']} ha analysed")
    return stats


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"grid {W}x{H}, pixel {PIXEL_HA:.4f} ha")
    trees = tree_mask()
    only = sys.argv[1:]  # optional: run just these scenario ids
    index = [run(sc, trees) if not only or sc["id"] in only else json.loads((OUT / sc["id"] / "stats.json").read_text())
             for sc in SCENARIOS]
    (OUT / "scenarios.json").write_text(json.dumps([{k: s[k] for k in ("id", "title", "index")} for s in index]))

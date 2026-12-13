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
from rasterio.vrt import WarpedVRT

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
        "note": "2021 was a record fire season in Nepal. Spring leaf-fall in sal forest also lowers NBR, so treat as candidate burn scars.",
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
    return day, by_day[day]


def read_band(items, band, resampling=Resampling.bilinear):
    """Read one band from all tiles onto our lat/lon grid."""
    out = np.zeros((H, W), dtype="float32")
    for it in items:
        with rasterio.open(it.assets[band].href) as src, WarpedVRT(
                src, crs="EPSG:4326", transform=GRID, width=W, height=H, resampling=resampling, nodata=0) as vrt:
            a = vrt.read(1).astype("float32")
        if band != "SCL":
            # images processed from 2022 on have 1000 added to every value, take it off
            if str(it.properties.get("s2:processing_baseline", "0")) >= "04.00":
                a = np.where(a > 0, a - 1000, 0)
            a = np.where(a > 0, a / 10_000, 0)
        fill = (out == 0) & (a != 0)
        out[fill] = a[fill]
    return out


def load(window):
    day, items = pick_scene(window)
    print(f"  {window} -> {day} ({len(items)} tile(s), cloud {[i.properties['eo:cloud_cover'] for i in items]})")
    names = ["B02", "B03", "B04", "B08", "B12", "SCL"]
    # the network is the slow part, so read all bands at the same time
    with ThreadPoolExecutor(6) as pool:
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
    items = list(catalog.search(collections=["esa-worldcover"], bbox=BBOX).items())
    out = np.zeros((H, W), dtype="uint8")
    for it in items:
        with rasterio.open(it.assets["map"].href) as src, WarpedVRT(
                src, crs="EPSG:4326", transform=GRID, width=W, height=H, resampling=Resampling.nearest) as vrt:
            a = vrt.read(1)
        out[out == 0] = a[out == 0]
    return out == 10  # WorldCover class 10 = tree cover


def truecolor_png(b, path):
    rgb = np.dstack([b["B04"], b["B03"], b["B02"]])
    rgb = np.clip(rgb / 0.25, 0, 1) ** (1 / 1.6)        # simple stretch for display only
    img = (rgb * 255).astype("uint8")
    Image.fromarray(img).save(path, optimize=True)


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
        flag = valid & (delta >= sc["threshold"])
        magnitude = delta
    flag, feats = polygons(flag, magnitude, min_px=7)  # about 0.3 ha minimum patch
    truecolor_png(pre, d / "before.png")
    truecolor_png(post, d / "after.png")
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
    index = [run(sc, trees) for sc in SCENARIOS]
    (OUT / "scenarios.json").write_text(json.dumps([{k: s[k] for k in ("id", "title", "index")} for s in index]))

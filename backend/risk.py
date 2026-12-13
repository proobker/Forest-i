"""Explainable analysis: gas anomaly detector and fire-weather risk index.

Every score comes with the factors that produced it so the dashboard can show *why*.
Nothing here is a calibrated fire detector; outputs are prompts for human verification.
"""
import math


class GasBaseline:
    """EWMA baseline + variance per sensor; flags readings far above the learned baseline.

    The MQ-2 heater needs minutes to settle, so the first `warmup` samples only train.
    The baseline is frozen while a reading is anomalous so smoke is not "learned" as normal.
    """

    def __init__(self, alpha=0.05, warmup=30, z_alert=4.0, min_rise=0.25):
        self.alpha, self.warmup, self.z_alert, self.min_rise = alpha, warmup, z_alert, min_rise
        self.n, self.mean, self.var = 0, 0.0, 0.0

    def update(self, x):
        x = float(x)
        if self.n == 0:
            self.mean = x
        std = math.sqrt(self.var) if self.var > 0 else max(abs(self.mean) * 0.02, 1.0)
        z = (x - self.mean) / std
        rise = (x - self.mean) / self.mean if self.mean else 0.0
        warming = self.n < self.warmup
        # Require both a statistical jump and a meaningful relative rise: avoids alerts on a flat, noise-free line.
        anomaly = (not warming) and z >= self.z_alert and rise >= self.min_rise
        if not anomaly:
            d = x - self.mean
            self.mean += self.alpha * d
            self.var = (1 - self.alpha) * (self.var + self.alpha * d * d)
        self.n += 1
        return {"baseline": round(self.mean, 1), "z": round(z, 2), "rise_pct": round(rise * 100, 1),
                "warming_up": warming, "anomaly": anomaly}


def angstrom(temp_c, rh):
    """Angström fire-danger index: I = RH/20 + (27 - T)/10. Lower = more dangerous.

    Bands (Langholz/Schmidt 1990s usage): <2.0 very favourable for fire, 2.0-2.5 favourable,
    2.5-4.0 unfavourable, >4.0 very unlikely.
    """
    return rh / 20 + (27 - temp_c) / 10


def fire_weather_risk(temp_c, rh, wind_kmh, dry_days, hotspots_near):
    """0-100 landscape fire-weather indicator with per-factor points. Inputs from Open-Meteo + FIRMS."""
    factors = []
    a = angstrom(temp_c, rh)
    pts = 45 if a < 2.0 else 30 if a < 2.5 else 12 if a < 4.0 else 0
    factors.append({"name": "Angström index", "value": round(a, 2), "points": pts,
                    "why": f"RH {rh:.0f}% and {temp_c:.1f}°C give I={a:.2f} (lower is drier/hotter; <2.5 favours fire)"})
    pts = min(20, dry_days * 3)
    factors.append({"name": "Days without rain", "value": dry_days, "points": pts,
                    "why": f"{dry_days} day(s) since ≥1 mm rain — fuels dry out"})
    pts = 15 if wind_kmh >= 25 else 8 if wind_kmh >= 12 else 0
    factors.append({"name": "Wind", "value": round(wind_kmh, 1), "points": pts,
                    "why": f"{wind_kmh:.0f} km/h wind; strong wind spreads fire"})
    pts = min(20, hotspots_near * 5)
    factors.append({"name": "Satellite hotspots nearby", "value": hotspots_near, "points": pts,
                    "why": f"{hotspots_near} VIIRS thermal anomaly(ies) within 30 km, last 7 days (unverified)"})
    score = min(100, sum(f["points"] for f in factors))
    return {"score": score, "level": level(score), "factors": factors}


def level(score):
    return "Very high" if score >= 75 else "High" if score >= 50 else "Moderate" if score >= 25 else "Low"


def dry_days_from(daily_precip):
    """Count trailing days (most recent last) with <1 mm rain."""
    n = 0
    for p in reversed(daily_precip):
        if p is None or p >= 1.0:
            break
        n += 1
    return n


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))

"""Gas spike detection and a simple fire-weather risk score.

Each score keeps the reasons behind it so the dashboard can explain it.
These are hints for a person to go and check, not a proper fire detector.
"""
import math


class GasBaseline:
    """Keeps a running average of the gas reading and flags big jumps above it.

    The MQ-2 needs time to heat up, so the first few readings are only used to learn.
    We don't update the average during a spike, otherwise smoke would start to look normal.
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
        # need a big jump AND at least a 25% rise, so tiny noise on a very flat signal doesn't trigger
        anomaly = (not warming) and z >= self.z_alert and rise >= self.min_rise
        if not anomaly:
            d = x - self.mean
            self.mean += self.alpha * d
            self.var = (1 - self.alpha) * (self.var + self.alpha * d * d)
        self.n += 1
        return {"baseline": round(self.mean, 1), "z": round(z, 2), "rise_pct": round(rise * 100, 1),
                "warming_up": warming, "anomaly": anomaly}


def angstrom(temp_c, rh):
    """Angström index: RH/20 + (27 - T)/10. Lower means more fire danger.

    Under 2.0 fire is very likely, 2.0-2.5 likely, 2.5-4.0 unlikely, over 4.0 very unlikely.
    """
    return rh / 20 + (27 - temp_c) / 10


def fire_weather_risk(temp_c, rh, wind_kmh, dry_days, hotspots_near):
    """Risk score from 0 to 100 for the pilot area, with the points each factor added."""
    factors = []
    a = angstrom(temp_c, rh)
    pts = 45 if a < 2.0 else 30 if a < 2.5 else 12 if a < 4.0 else 0
    factors.append({"name": "Angström index", "value": round(a, 2), "points": pts,
                    "why": f"RH {rh:.0f}% and {temp_c:.1f}°C give I={a:.2f} (lower is drier/hotter; <2.5 favours fire)"})
    pts = min(20, dry_days * 3)
    factors.append({"name": "Days without rain", "value": dry_days, "points": pts,
                    "why": f"{dry_days} day(s) since ≥1 mm rain, fuels dry out"})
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
    """How many days in a row (counting back from the latest) had less than 1 mm of rain."""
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


def score_trials(windows, alert_times, grace_s=30):
    """Compare alerts with the times we really made smoke.

    windows: list of (start, stop) for each controlled smoke test.
    alert_times: when gas/camera alerts were raised.
    An alert up to grace_s after a test ends still counts for that test.
    """
    trials, used = [], set()
    windows = sorted(windows)
    for i, (start, stop) in enumerate(windows):
        end = stop + grace_s
        if i + 1 < len(windows):
            end = min(end, windows[i + 1][0])  # an alert belongs to one test only
        hits = [t for t in alert_times if start <= t < end]
        used.update(hits)
        trials.append({"start": start, "stop": stop, "detected": bool(hits),
                       "delay_s": round(min(hits) - start, 1) if hits else None})
    false_alerts = [t for t in alert_times if t not in used]
    delays = sorted(t["delay_s"] for t in trials if t["detected"])
    return {
        "trials": trials,
        "detected": len(delays),
        "missed": len(trials) - len(delays),
        "false_alerts": len(false_alerts),
        "mean_delay_s": round(sum(delays) / len(delays), 1) if delays else None,
        "max_delay_s": delays[-1] if delays else None,
    }

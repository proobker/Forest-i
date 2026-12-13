"""Situation report for the field team: what is happening now and fire risk for the next 3 days.

The numbers (risk per day) come from our own rules in risk.py using the Open-Meteo forecast.
If ANTHROPIC_API_KEY is set, Claude writes them up as a short WhatsApp message.
Without a key we still send a plain report built from the same numbers.
"""
import json
import os
import time
import urllib.parse
from pathlib import Path

import config
import public_data
import risk

MODEL = "claude-opus-5-5"
SAT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "data"

SYSTEM = """You write fire situation reports for a forest field team in Nepal. They read them on WhatsApp on a phone.

You get JSON with: current fire-weather risk, a 4-day risk forecast (computed by our rules from the weather forecast),
NASA satellite heat signals (hotspots), local sensor readings, open alerts and satellite change results.

Write the report:
- Plain text with WhatsApp formatting (*bold*), short lines, under 900 characters.
- Start with one line: overall status and the risk level for today.
- Then the forecast, one line per day: day name, risk level and score, and the main reason.
- Then hotspots nearby, open alerts and anything wrong with the sensors (offline, wiring fault).
- End with 1 to 3 clear actions for the team, then one line in Nepali that sums up the risk.
- Use only the numbers given. Hotspots are heat signals that still need checking, not confirmed fires. Don't invent data."""


def forecast_risk(hotspots_near):
    """Risk score for today and the next 3 days, from the daily forecast."""
    p = config.PILOT
    d = public_data.forecast(p["lat"], p["lon"])["daily"]
    first = len(d["time"]) - 4  # the last 4 days in the list are today + 3
    out = []
    for i in range(first, len(d["time"])):
        dry = risk.dry_days_from(d["precipitation_sum"][:i + 1])
        r = risk.fire_weather_risk(d["temperature_2m_max"][i], d["relative_humidity_2m_min"][i],
                                   d["wind_speed_10m_max"][i], dry, hotspots_near)
        out.append({"date": d["time"][i], "score": r["score"], "level": r["level"],
                    "max_temp_c": d["temperature_2m_max"][i], "min_humidity": d["relative_humidity_2m_min"][i],
                    "max_wind_kmh": d["wind_speed_10m_max"][i], "rain_mm": d["precipitation_sum"][i],
                    "dry_days": dry})
    return out


def gather(risk_now, sensors, alerts, hotspots):
    facts = {
        "time_npt": time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 5.75 * 3600)),
        "area": config.PILOT["name"],
        "risk_now": {"score": risk_now["score"], "level": risk_now["level"],
                     "factors": [f"{f['name']}: +{f['points']} ({f['why']})" for f in risk_now["factors"]]},
        "hotspots_nepal_7d": len(hotspots["points"]),
        "hotspots_within_30km": len(risk_now["hotspots_near"]),
        "open_alerts": [f"{a['severity']} {a['kind']}: {a['message']}" for a in alerts if not a["acked_ts"]][:5],
        "sensors": [{k: s.get(k) for k in ("device_id", "online", "temperature", "humidity", "gas_raw",
                                             "gas_anomaly", "gas_warming_up", "gas_wiring_fault")} for s in sensors],
        "satellite_change": [],
    }
    try:
        facts["forecast"] = forecast_risk(len(risk_now["hotspots_near"]))
    except Exception as e:
        facts["forecast"] = []
        facts["forecast_error"] = str(e)
    for f in sorted(SAT_DIR.glob("*/stats.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        facts["satellite_change"].append(f"{s['title']}: {s['flagged_ha']} ha flagged in {s['patches']} patches "
                                         f"({s['before']['date']} to {s['after']['date']})")
    return facts


def plain_report(facts):
    lines = [f"*forest-i report* {facts['time_npt']} NPT", facts["area"],
             f"Fire risk now: *{facts['risk_now']['level']}* ({facts['risk_now']['score']}/100)", ""]
    for d in facts["forecast"]:
        day = time.strftime("%a %d %b", time.strptime(d["date"], "%Y-%m-%d"))
        lines.append(f"{day}: {d['level']} ({d['score']}) · {d['max_temp_c']}°C, RH {d['min_humidity']}%, "
                     f"wind {d['max_wind_kmh']} km/h, {d['dry_days']} dry days")
    lines += ["", f"Hotspots: {facts['hotspots_within_30km']} within 30 km, {facts['hotspots_nepal_7d']} in Nepal (7 days)"]
    lines += [f"Alert: {a}" for a in facts["open_alerts"]] or ["No open alerts"]
    return "\n".join(lines)


def ai_report(facts):
    """Returns (text, who wrote it). Falls back to the plain report if the AI can't be used."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return plain_report(facts), "rules (no ANTHROPIC_API_KEY set)"
    import anthropic
    client = anthropic.Anthropic(timeout=90, max_retries=1)
    try:
        r = client.beta.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",  # another model takes over if one declines
            messages=[{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}])
    except anthropic.AuthenticationError:
        return plain_report(facts), "rules (API key rejected)"
    except anthropic.APIConnectionError:
        return plain_report(facts), "rules (no connection to the AI)"
    except anthropic.APIStatusError as e:
        return plain_report(facts), f"rules (AI error {e.status_code})"
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    if r.stop_reason == "refusal" or not text:
        return plain_report(facts), "rules (AI gave no report)"
    return text, r.model


def whatsapp_link(text):
    to = "".join(c for c in config.WHATSAPP_TO if c.isdigit())
    return f"https://wa.me/{to}?text={urllib.parse.quote(text)}"

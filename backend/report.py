"""Situation report for the field team: what is happening now and fire risk for the next 3 days.

The numbers (risk per day) come from our own rules in risk.py using the Open-Meteo forecast.
The local AI writes them up as a short WhatsApp message. Any OpenAI-style chat API works
(default: Ollama on the local network; or Gemini / Groq / Pollinations). If the AI fails we send a plain report.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import ai
import config
import public_data
import risk

SAT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "data"

SYSTEM = """You write fire situation reports for a forest field team in Nepal. They read them on WhatsApp on a phone.

You get JSON with: current fire-weather risk, a 4-day risk forecast (computed by our rules from the weather forecast),
NASA satellite heat signals (hotspots), local sensor readings, open alerts, the latest AI fire check
and satellite change results.

Write a summary a busy ranger reads in 10 seconds:
- Plain text with WhatsApp formatting (*bold*), short lines, under 600 characters.
- Line 1: exactly one emoji (🟢 calm, 🟡 watch, 🔴 act now), then today's fire risk level.
- Line 2: fire or no fire at the station, from ai_fire_check, in plain words.
- Then the forecast as one line: each day's short name and risk level only.
- Then "Hotspots: <hotspots_within_30km> within 30 km (<hotspots_nepal_7d> in Nepal this week)".
- Then one line each, only if there is something wrong: open alerts, sensors offline or faulty.
- End with at most 2 actions. English only.
- No tables, no long numbers. Use only the facts given. Hotspots are heat signals that still need checking,
  not confirmed fires. Don't invent data."""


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
        out.append({"date": d["time"][i], "day": time.strftime("%a", time.strptime(d["time"][i], "%Y-%m-%d")),
                    "score": r["score"], "level": r["level"],
                    "max_temp_c": d["temperature_2m_max"][i], "min_humidity": d["relative_humidity_2m_min"][i],
                    "max_wind_kmh": d["wind_speed_10m_max"][i], "rain_mm": d["precipitation_sum"][i],
                    "dry_days": dry})
    return out


def gather(risk_now, sensors, alerts, hotspots, ai_check=None):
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
    if ai_check and ai_check.get("ts"):
        facts["ai_fire_check"] = {k: ai_check.get(k) for k in ("fire", "confidence", "reason", "by")}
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


LEVEL_ICON = {"Low": "🟢", "Moderate": "🟡", "High": "🟠", "Very high": "🔴"}


def plain_report(facts):
    """Short summary from the rules, used when the AI is off or fails."""
    r = facts["risk_now"]
    lines = [f"{LEVEL_ICON.get(r['level'], '')} *forest-i* {facts['time_npt']} NPT", facts["area"],
             f"Fire risk now: *{r['level']}* ({r['score']}/100)"]
    c = facts.get("ai_fire_check")
    if c and c.get("fire") is not None:
        lines.append(f"Station: {'possible fire' if c['fire'] else 'no fire seen'} ({c['confidence']}% sure)")
    if facts["forecast"]:
        days = [f"{time.strftime('%a', time.strptime(d['date'], '%Y-%m-%d'))} {d['level']}" for d in facts["forecast"]]
        lines.append("Next days: " + " · ".join(days))
    lines.append(f"Hotspots: {facts['hotspots_within_30km']} within 30 km")
    alerts = facts["open_alerts"]
    lines.append(f"Alerts: {len(alerts)} open" if alerts else "Alerts: none")
    lines += [f"• {a}" for a in alerts[:3]]
    return "\n".join(lines)


def ai_report(facts):
    """Returns (text, who wrote it). Falls back to the plain report if the AI can't be used."""
    if not config.AI_URL:
        return plain_report(facts), "rules (AI turned off)"
    try:
        text = ai.chat([{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": json.dumps(facts, ensure_ascii=False)}])
    except Exception as e:
        return plain_report(facts), f"rules (AI unavailable: {e})"
    return text, f"AI ({config.AI_MODEL})"


def _to():
    return "".join(c for c in config.WHATSAPP_TO if c.isdigit())


def whatsapp_link(text):
    return f"https://wa.me/{_to()}?text={urllib.parse.quote(text)}"


def telegram_on():
    return bool(config.TELEGRAM_TOKEN and config.TELEGRAM_CHAT_ID)


def _post_json(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        r.read()


def send_telegram(text):
    """Sends a message to the team's Telegram chat through the bot. Raises if it fails."""
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
    body = {"chat_id": config.TELEGRAM_CHAT_ID, "text": text}
    try:
        _post_json(url, {**body, "parse_mode": "Markdown"})  # *bold* as in the WhatsApp text
    except urllib.error.HTTPError as e:
        if e.code != 400:
            raise
        # an odd * or _ (like UNO_PANEL) breaks Telegram's Markdown, so send it as plain text
        _post_json(url, body)

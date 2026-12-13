"""Local AI (Ollama by default) through the OpenAI-style chat API.

Two jobs: decide if the live data looks like a fire, and write the WhatsApp report.
Callers fall back to the old rules when the AI is off or fails.
"""
import base64
import json
import re
import urllib.request

import config

FIRE_SYSTEM = """You watch a small forest fire sensor station in Nepal. Decide if there is likely a fire or smoke right now.

You get JSON with the latest sensor readings (temperature, humidity, MQ-2 gas reading with its learned baseline,
z-score and % rise), how much of the camera frame is flame coloured, and any rule hits. You may also get a camera photo.

MQ-2 notes: it reacts to smoke but also to other gases; ignore it while warming up or with a wiring fault.
Flame colour alone can be an orange object. Two signs together (gas rise + flame in the photo, heat + gas) are stronger.

Answer only with JSON: {"fire": true or false, "confidence": 0-100, "reason": "one short plain sentence"}
confidence is how sure you are of your answer (so a clear "no fire" has high confidence)."""


def chat(messages, timeout=120, json_mode=False):
    """Returns the model's answer text. Raises if the AI can't be reached or gives nothing."""
    body = {"model": config.AI_MODEL, "messages": messages}
    if config.AI_EFFORT:
        body["reasoning_effort"] = config.AI_EFFORT
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    headers = {"Content-Type": "application/json", "User-Agent": "forest-i/0.1"}
    if config.AI_KEY:
        headers["Authorization"] = f"Bearer {config.AI_KEY}"
    req = urllib.request.Request(config.AI_URL, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"].strip()
    if not text:
        raise ValueError("empty answer")
    return text


def fire_check(facts, jpeg=None):
    """Asks the AI if the data looks like a fire. Returns {"fire", "confidence", "reason"}."""
    content = json.dumps(facts, ensure_ascii=False)
    if jpeg and config.AI_VISION:
        content = [{"type": "text", "text": content},
                   {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}}]
    text = chat([{"role": "system", "content": FIRE_SYSTEM}, {"role": "user", "content": content}],
                timeout=90, json_mode=True)
    return parse_verdict(text)


def parse_verdict(text):
    # small models sometimes wrap the JSON in extra words
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON in answer: {text[:80]}")
    v = json.loads(m.group(0))
    fire = v.get("fire")
    if isinstance(fire, str):
        fire = fire.strip().lower() in ("true", "yes")
    return {"fire": bool(fire),
            "confidence": max(0, min(100, int(float(v.get("confidence") or 0)))),
            "reason": str(v.get("reason", "")).strip()[:200]}

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
fastapi_testclient = pytest.importorskip("fastapi.testclient")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import db
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(db, "_conn", None)
    import config
    import main
    monkeypatch.setattr(config, "GAS_WARMUP_S", 60)
    monkeypatch.setattr(config, "AI_URL", "")  # rules only, unless a test turns the AI on
    monkeypatch.setattr(config, "TELEGRAM_TOKEN", "")
    main.baselines.clear()
    main.last_suspect.clear()
    main.relay.update(ts=0.0, ip=None, cmds=[])
    # no "with" block, so the startup threads (serial, camera, FIRMS) don't run
    return fastapi_testclient.TestClient(main.app)


def test_sensor_reading_is_stored_and_returned(client):
    r = client.post("/api/sensor", json={"device_id": "NODE_T", "gas_raw": 1200, "gas_voltage": 0.97})
    assert r.status_code == 200
    latest = client.get("/api/sensors").json()
    assert latest[0]["device_id"] == "NODE_T" and latest[0]["gas_raw"] == 1200
    assert latest[0]["gas_warming_up"] is True


def test_bad_sensor_input_is_rejected(client):
    assert client.post("/api/sensor", json={"device_id": "x; drop table", "gas_raw": 1}).status_code == 422
    assert client.post("/api/sensor", json={"device_id": "ok", "gas_raw": 99999}).status_code == 422


def test_gas_spike_raises_one_alert(client):
    for i in range(40):
        client.post("/api/sensor", json={"device_id": "NODE_T", "gas_raw": 1000 + (i % 3)})
    client.post("/api/sensor", json={"device_id": "NODE_T", "gas_raw": 2000})
    client.post("/api/sensor", json={"device_id": "NODE_T", "gas_raw": 2100})
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1 and alerts[0]["kind"] == "gas"
    assert client.post("/api/alerts/ack", json={}).json()["acked"] == 1


def test_only_known_commands_are_allowed(client):
    assert client.post("/api/command", json={"cmd": "rm -rf"}).status_code == 400
    assert client.post("/api/command", json={"cmd": "PUMP 3000"}).status_code == 400
    r = client.post("/api/command", json={"cmd": "buzz 400"})
    assert r.status_code == 200 and r.json()["cmd"] == "BUZZ 400"


def test_trial_report(client):
    assert client.post("/api/trial", json={"action": "stop"}).status_code == 400
    assert client.post("/api/trial", json={"action": "start"}).status_code == 200
    assert client.post("/api/trial", json={"action": "stop"}).status_code == 200
    rep = client.get("/api/trial/report").json()
    assert len(rep["trials"]) == 1 and rep["missed"] == 1


def test_loose_mq2_wire_gives_wiring_notice_not_smoke(client):
    import main
    main.on_uno({"dev": "UNO_PANEL", "t": 23, "h": 48, "ldr": 680, "gas": 650, "gas_ok": 0})
    reading = client.get("/api/sensors").json()[0]
    assert reading["gas_wiring_fault"] is True and "gas_raw" not in reading
    assert [a["kind"] for a in client.get("/api/alerts").json()] == ["sensor"]
    main.on_uno({"dev": "UNO_PANEL", "gas": 0, "gas_ok": 1})  # stuck at 0: also a wiring fault
    assert client.get("/api/sensors").json()[0]["gas_wiring_fault"] is True


def test_report_without_ai_key_still_gives_forecast(client, monkeypatch):
    import config
    import public_data
    import report
    monkeypatch.setattr(config, "AI_URL", "")
    monkeypatch.setattr(config, "WHATSAPP_TO", "+977 98-0000-0000")
    days = [f"2026-12-{d:02d}" for d in range(1, 19)]
    monkeypatch.setattr(public_data, "forecast", lambda lat, lon: {"daily": {
        "time": days, "precipitation_sum": [0] * 18, "temperature_2m_max": [30] * 18,
        "relative_humidity_2m_min": [20] * 18, "wind_speed_10m_max": [15] * 18}})
    risk_now = {"score": 60, "level": "High", "factors": [], "hotspots_near": []}
    facts = report.gather(risk_now, [], [], {"points": []})
    assert [d["date"] for d in facts["forecast"]] == days[-4:]
    text, by = report.ai_report(facts)
    assert by.startswith("rules") and "Fire risk now: *High*" in text
    assert "Next days:" in text and len(text) < 600
    assert report.whatsapp_link(text).startswith("https://wa.me/9779800000000?text=")


def test_hot_and_dry_reading_raises_alerts(client):
    client.post("/api/sensor", json={"device_id": "UNO_PANEL", "temperature": 50, "humidity": 10})
    kinds = sorted(a["kind"] for a in client.get("/api/alerts").json())
    assert kinds == ["humidity", "temp"]


def spike(client):
    for i in range(40):
        client.post("/api/sensor", json={"device_id": "NODE_T", "gas_raw": 1000 + (i % 3)})
    client.post("/api/sensor", json={"device_id": "NODE_T", "gas_raw": 2000})


def ai_answers(monkeypatch, answer):
    import ai
    import config
    import main
    monkeypatch.setattr(config, "AI_URL", "http://ai.test")

    def fake(facts, jpeg=None):
        if isinstance(answer, Exception):
            raise answer
        return ai.parse_verdict(answer)
    monkeypatch.setattr(ai, "fire_check", fake)
    return main


def test_ai_confirms_gas_spike(client, monkeypatch):
    main = ai_answers(monkeypatch, 'Sure: {"fire": "true", "confidence": 88, "reason": "Gas jumped fast."}')
    spike(client)
    assert client.get("/api/alerts").json() == []  # waits for the AI
    main.ai_decide([main.suspects.get_nowait()])
    alerts = client.get("/api/alerts").json()
    assert [a["kind"] for a in alerts] == ["gas"] and "AI 88% sure" in alerts[0]["message"]


def test_ai_says_not_fire_so_no_alert(client, monkeypatch):
    main = ai_answers(monkeypatch, '{"fire": false, "confidence": 70, "reason": "Small rise, no flame."}')
    spike(client)
    main.ai_decide([main.suspects.get_nowait()])
    assert client.get("/api/alerts").json() == []
    assert main.ai_state["fire"] is False


def test_ai_down_falls_back_to_rules(client, monkeypatch):
    main = ai_answers(monkeypatch, ConnectionError("refused"))
    spike(client)
    main.ai_decide([main.suspects.get_nowait()])
    assert [a["kind"] for a in client.get("/api/alerts").json()] == ["gas"]
    assert main.ai_state["by"].startswith("rules")


def test_ai_finds_fire_on_its_own(client, monkeypatch):
    main = ai_answers(monkeypatch, '{"fire": true, "confidence": 90, "reason": "Flames in the photo."}')
    main.ai_decide([])
    a = client.get("/api/alerts").json()[0]
    assert a["kind"] == "ai_fire" and a["severity"] == "critical"


def test_telegram_falls_back_to_plain_text(monkeypatch):
    import urllib.error
    import report
    sent = []

    def fake_post(url, body):
        sent.append(body)
        if "parse_mode" in body:  # Telegram refuses the Markdown, e.g. for UNO_PANEL
            raise urllib.error.HTTPError(url, 400, "Bad Request", {}, None)
    monkeypatch.setattr(report, "_post_json", fake_post)
    report.send_telegram("*forest-i* UNO_PANEL ok")
    assert len(sent) == 2 and "parse_mode" not in sent[1] and sent[1]["text"] == "*forest-i* UNO_PANEL ok"


def test_pi_relay_forwards_uno_and_gets_commands_back(client):
    r = client.post("/api/relay/uno", json={"dev": "UNO_PANEL", "t": 24.5, "h": 49, "ldr": 700, "gas": 80, "gas_ok": 1})
    assert r.status_code == 200 and r.json()["cmds"] == ["ALERT 0"]  # lights put in step on connect
    assert client.get("/api/sensors").json()[0]["temperature"] == 24.5
    assert client.get("/api/status").json()["serial"]["connected"] is True
    assert client.post("/api/command", json={"cmd": "BUZZ 300"}).json()["sent"] is True
    assert client.post("/api/relay/uno", json={"dev": "UNO_PANEL", "gas": 81}).json()["cmds"] == ["BUZZ 300"]
    client.post("/api/relay/uno", json={"evt": "sw2"})  # field report from the Pi's buttons
    assert client.get("/api/alerts").json()[0]["kind"] == "field_report"


def test_pi_relay_rejects_bad_input(client):
    assert client.post("/api/relay/uno", json={"dev": "x; drop", "t": 1}).status_code == 400
    assert client.post("/api/relay/uno", json={"t": "hot"}).status_code == 400
    assert client.post("/api/relay/camera", content=b"not a jpeg").status_code == 400
    jpeg = b"\xff\xd8" + b"0" * 100
    assert client.post("/api/relay/camera", content=jpeg).status_code == 200
    assert client.get("/api/camera.jpg").content == jpeg

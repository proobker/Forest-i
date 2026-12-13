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
    main.baselines.clear()
    # no "with" block, so the startup threads (serial, camera, FIRMS) don't run
    return fastapi_testclient.TestClient(main.app)


def test_sensor_reading_is_stored_and_returned(client):
    r = client.post("/api/sensor", json={"device_id": "ESP32_T", "gas_raw": 1200, "gas_voltage": 0.97})
    assert r.status_code == 200
    latest = client.get("/api/sensors").json()
    assert latest[0]["device_id"] == "ESP32_T" and latest[0]["gas_raw"] == 1200
    assert latest[0]["gas_warming_up"] is True


def test_bad_sensor_input_is_rejected(client):
    assert client.post("/api/sensor", json={"device_id": "x; drop table", "gas_raw": 1}).status_code == 422
    assert client.post("/api/sensor", json={"device_id": "ok", "gas_raw": 99999}).status_code == 422


def test_gas_spike_raises_one_alert(client):
    for i in range(40):
        client.post("/api/sensor", json={"device_id": "ESP32_T", "gas_raw": 1000 + (i % 3)})
    client.post("/api/sensor", json={"device_id": "ESP32_T", "gas_raw": 2000})
    client.post("/api/sensor", json={"device_id": "ESP32_T", "gas_raw": 2100})
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1 and alerts[0]["kind"] == "gas"
    assert client.post("/api/alerts/ack", json={}).json()["acked"] == 1


def test_only_known_commands_and_pump_is_capped(client):
    assert client.post("/api/command", json={"cmd": "rm -rf"}).status_code == 400
    assert client.post("/api/command", json={"cmd": "PUMP 60000"}).status_code == 400
    r = client.post("/api/command", json={"cmd": "pump 3000"})
    assert r.status_code == 200 and r.json()["cmd"] == "PUMP 3000"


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

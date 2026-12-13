import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
import risk  # noqa: E402


def test_gas_baseline_flags_spike_not_noise():
    random.seed(1)
    g = risk.GasBaseline(warmup=20)
    for _ in range(200):
        r = g.update(1000 + random.gauss(0, 15))
        assert not r["anomaly"]
    spike = g.update(1800)
    assert spike["anomaly"] and spike["z"] > 4
    # baseline frozen during the spike
    assert abs(spike["baseline"] - 1000) < 20


def test_gas_baseline_silent_during_warmup():
    g = risk.GasBaseline(warmup=10)
    assert not any(g.update(v)["anomaly"] for v in [100, 3000, 100, 3000, 100])


def test_angstrom_bands():
    assert risk.angstrom(35, 20) < 2.0   # hot and dry
    assert risk.angstrom(15, 80) > 4.0   # cool and humid


def test_fire_weather_risk_is_explained_and_bounded():
    hot = risk.fire_weather_risk(36, 15, 30, 20, 10)
    assert hot["score"] == 100 and hot["level"] == "Very high"
    assert {f["name"] for f in hot["factors"]} >= {"Angström index", "Wind"}
    calm = risk.fire_weather_risk(12, 85, 3, 0, 0)
    assert calm["score"] == 0 and calm["level"] == "Low"


def test_dry_days_and_distance():
    assert risk.dry_days_from([5, 0, 0.2, 0]) == 3
    assert risk.dry_days_from([0, 0, 2]) == 0
    assert 85 < risk.haversine_km(27.7172, 85.324, 27.5291, 84.3542) < 110  # Kathmandu–Bharatpur ~97 km


def test_score_trials_counts_hits_misses_and_false_alerts():
    windows = [(100, 130), (200, 230), (300, 330)]
    alerts = [104, 106, 250, 500]   # 250 is inside the grace time of test 2, 500 is a false alert
    r = risk.score_trials(windows, alerts, grace_s=30)
    assert r["detected"] == 2 and r["missed"] == 1 and r["false_alerts"] == 1
    assert r["trials"][0]["delay_s"] == 4 and r["max_delay_s"] == 50


def test_score_trials_back_to_back_tests_do_not_share_an_alert():
    r = risk.score_trials([(0, 100), (101, 120)], [101.5], grace_s=30)
    assert [t["detected"] for t in r["trials"]] == [False, True]


def test_nepal_border_filter():
    import public_data
    assert public_data.in_nepal(85.324, 27.7172)       # Kathmandu
    assert not public_data.in_nepal(80.909, 27.917)    # Lakhimpur, India (inside the bbox)


def test_failed_firms_feed_keeps_last_points(monkeypatch, tmp_path):
    import public_data
    monkeypatch.setattr(public_data, "SNAPSHOT", tmp_path / "h.json")
    old = [{"satellite": "VIIRS NOAA-21", "lat": 27.5, "lon": 85.0}]
    monkeypatch.setattr(public_data, "_latest", {"data": {"points": old}})

    def fake_get(url, ttl):  # only the NOAA-20 (J1) file downloads, and it has no Nepal points
        if "J1" in url:
            return ""
        raise OSError("timeout")
    monkeypatch.setattr(public_data, "_get", fake_get)
    monkeypatch.setattr(public_data, "_parse_firms", lambda body, sat, bbox: [])
    assert public_data.refresh_hotspots()["points"] == old

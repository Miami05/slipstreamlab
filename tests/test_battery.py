"""Offline tests for the per-race flat-out speed drops."""
import json

import numpy as np
import pytest

from slipstream import battery, build, energy, model
from tests.test_energy import make_trace
from tests.test_review_fixes import finish_flags, make_rd


@pytest.fixture
def field(monkeypatch):
    rd = finish_flags(make_rd(n_laps=14))
    rd.session.update(year=2026, round=1, location="Test", meeting_key=1,
                      date_start="2026-03-01T10:00:00Z")
    rd.drivers["code"] = ["AAA", "BBB"]
    rd.drivers["team"] = ["Haas F1 Team", "Haas Junior"]
    # The second car is close only at the crossing between laps 3 and 4.
    behind = rd.laps.driver_number == 2
    rd.laps.loc[behind, "t0"] += 1.0
    rd.laps.loc[behind & (rd.laps.lap_number == 4), "t0"] -= 0.25
    rd.laps.loc[rd.laps.lap_number == 5, "blue"] = True
    rd.laps.loc[rd.laps.lap_number == 6, "wet"] = True
    rd.laps.loc[rd.laps.lap_number == 14, "finish"] = True
    for dn in rd.drivers.index:
        rd._tele[dn] = {"t": rd.race_start + np.arange(400) / 4, "speed": np.arange(400.)}

    def trace(dn, lap):
        tr = make_trace(clip_fall=8.76 if dn == 1 else 2.36, n=1001)
        tr["speed"] += 0.75
        return tr

    monkeypatch.setattr(rd, "lap_trace", trace)
    race = {"slug": "2026-01-test", "name": "Test Race",
            "drivers": [{"number": dn, **d} for dn, d in rd.drivers.to_dict("index").items()],
            "moments": [{"driver": "AAA", "lap": 7, "kind": "battery_low",
                         "label": "Lost power (maybe battery)", "confidence": "medium"},
                        {"driver": "AAA", "kind": "tyre_wear"}]}
    return rd, race


def export(rd, race):
    gaps = energy.gap_ahead_table(rd)
    _, ctx = energy.detect(rd, gaps=gaps)
    return battery.build(rd, race, ctx, gaps, [[0.1, 0.5], [0.2, 0.4]])


def test_2027_makers_and_exact_alpine_names(field):
    engines = battery.load_engines(2027)
    assert battery.load_engines(2026).items() <= engines.items()
    for name in ("Alpine", "BWT Alpine F1 Team", "Gucci Racing Alpine",
                 "Gucci Racing Alpine Formula One Team"):
        assert engines[name] == "Mercedes"
    rd, race = field
    rd.session["year"] = 2027
    race["drivers"][0]["team"] = "Gucci Racing Alpine"
    race["drivers"][1]["team"] = "Alpine Junior"
    assert [d["engine"] for d in export(rd, race)["drivers"]] == ["Mercedes", "unknown"]


def test_missing_season_never_inherits_a_supplier(field, capsys):
    rd, race = field
    rd.session["year"] = 2099
    assert battery.load_engines(2099) == {}
    assert "engine maker unknown for 2099" in capsys.readouterr().out
    data = export(rd, race)
    assert "engine maker unknown for 2099" in data["notes"]
    assert all(d["engine"] == "unknown" for d in data["drivers"])


def test_shape_rounding_stints_and_links(field):
    obj = export(*field)
    assert obj["version"] == 1 and obj["slug"] == "2026-01-test" and obj["name"] == "Test Race"
    assert obj["licence"] == "Data: OpenF1 (CC BY-NC-SA 4.0)"
    assert "290 km/h" in obj["notes"]
    assert obj["track"] == [[0.1, 0.5], [0.2, 0.4]]
    a, b = obj["drivers"]
    assert (a["code"], a["name"], a["team"], a["colour"]) == ("AAA", "Name1", "Haas F1 Team", "#112233")
    assert a["engine"] == "Ferrari" and b["engine"] == "unknown"
    assert a["stints"] == [[1, 10, "MEDIUM"], [11, 14, "HARD"]]
    assert a["findings"] == [{"lap": 7, "kind": "battery_low",
                              "label": "Lost power (maybe battery)", "confidence": "medium"}]
    assert b["findings"] == []
    assert a["laps"]["2"] == [[0, 9, 0.47, 301]]
    assert b["laps"]["2"] == [[0, 2, 0.47, 301]]
    assert obj["straights"] == [{"idx": 0, "fs": 0.30, "fb": 0.62, "length_m": 1595,
                                 "field_median_fall": 8.8}]
    json.dumps(obj, allow_nan=False)


def test_only_clean_laps_and_field_median_after_traffic_filter(field):
    rd, race = field
    obj = export(rd, race)
    a, b = obj["drivers"]
    assert a["dropped_close_laps"] == 0 and b["dropped_close_laps"] == 2
    assert set(a["laps"]) == {"2", "3", "4", "7", "8", "9", "12", "13"}
    assert set(b["laps"]) == set(a["laps"]) - {"3", "4"}
    # With all the gaps at exactly one second, both drivers contribute equally.
    rd.laps.loc[(rd.laps.driver_number == 2) & (rd.laps.lap_number == 4), "t0"] += 0.25
    assert export(rd, race)["straights"][0]["field_median_fall"] == 5.6


def test_last_50_metres_excluded_without_changing_detector(field, monkeypatch):
    rd, race = field
    tr = make_trace(clip_fall=0, n=1001)
    tr["speed"][611:620] -= np.arange(1, 10) * 2  # 45 to 5 m before braking
    monkeypatch.setattr(rd, "lap_trace", lambda dn, lap: tr)
    straight, = energy.find_straights({(1, 2): tr})
    assert energy.clip_feature(tr, straight)["fall"] > 0
    assert export(rd, race)["drivers"][0]["laps"]["2"][0][1] == 0


def test_nonfinite_passes_are_omitted(field, monkeypatch):
    rd, race = field
    tr = make_trace(n=1001)
    tr["speed"][450] = np.nan
    monkeypatch.setattr(rd, "lap_trace", lambda dn, lap: tr)
    obj = export(rd, race)
    assert all(not d["laps"] for d in obj["drivers"])
    assert obj["straights"][0]["field_median_fall"] is None
    json.dumps(obj, allow_nan=False)


def test_build_removes_stale_file_and_logs_skip_for_repeated_speed(field, monkeypatch, tmp_path):
    rd, race = field
    for tele in rd._tele.values():
        tele["speed"] = np.repeat(np.arange(100.), 4)
    monkeypatch.setattr(model, "session_for_round", lambda year, rnd: rd.session)
    monkeypatch.setattr(model, "meeting_name", lambda key, fallback: race["name"])
    monkeypatch.setattr(model, "load_race", lambda session: rd)
    monkeypatch.setattr(build.cmp, "fetch_lap_path", lambda *args: None)
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")
    path = tmp_path / race["slug"] / "battery.json"
    path.parent.mkdir()
    path.write_text("{}")
    logs = []
    result = build.build(2026, 1, out_root=tmp_path, log=logs.append)
    assert not path.exists() and "battery.json" not in result["sizes"]
    assert any("NOTE: battery.json skipped" in line and "repeated samples" in line for line in logs)

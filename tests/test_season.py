import json

from slipstream import season


def driver(team, engine, *rows):
    return {"team": team, "engine": engine, "colour": "#FA0011", "laps": {"2": rows}}


def write_race(root, slug, *drivers):
    path = root / slug / "battery.json"
    path.parent.mkdir()
    data = {"slug": slug, "name": "Demo race", "drivers": drivers, "straights": [
        {"idx": 2, "length_m": 499, "field_median_fall": 0},
        {"idx": 4, "length_m": 500, "field_median_fall": 3},
        {"idx": 5, "length_m": 920, "field_median_fall": 10},
        {"idx": 6, "length_m": 720, "field_median_fall": None},
        {"idx": 7, "length_m": 610, "field_median_fall": 2.2},
    ]}
    path.write_text(json.dumps(data), encoding="utf-8")


def test_team_pools_passes_and_uses_each_straights_baseline(tmp_path):
    slug = "2026-03-demo"
    write_race(tmp_path, slug,
               driver("Red", "West", [2, 50, .5, 340], [4, 1, .6, 300], [5, 10, .7, 299]),
               driver("Red", "West", [4, 9, .4, 289], [5, 20, .5, 330], [6, 18, .4, 330]))
    data = season.build_season(2026, tmp_path)
    assert data["races"] == [{"slug": slug, "round": 3, "name": "Demo race", "longest_straight_m": 920}]
    team, = data["makers"][0]["teams"]
    # Excesses -2, 0, 6, 10. Only the last two contribute a drop speed.
    assert team["races"][slug] == {"n_passes": 4, "big_drop_share": 0.5, "median_excess": 3, "p25": -0.5, "p75": 7,
                                   "median_drop_peak_kmh": 309.5, "share_300": 0.5}


def test_season_pools_shares_weights_medians_equally_and_groups_alphabetically(tmp_path):
    write_race(tmp_path, "2026-10-late", driver("Red", "West", [4, 12, .5, 310]))
    write_race(tmp_path, "2026-2-early",
               driver("Red", "West", *([[4, 2, .4, 288]] * 5)),
               driver("Blue", "West", [5, 11, .4, 300]),
               driver("Green", "East", [5, 8, .4, 301]))
    write_race(tmp_path, "2025-01-other", driver("Green", "East", [5, 0, .4, 299]))
    data = season.build_season(2026, tmp_path)
    assert [r["round"] for r in data["races"]] == [2, 10]
    assert [m["engine"] for m in data["makers"]] == ["East", "West"]
    blue, red = data["makers"][1]["teams"]
    assert (blue["team"], red["team"]) == ("Blue", "Red")
    assert red["season"] == {"n_races": 2, "n_passes": 6, "big_drop_share": 0.167,
                             "median_excess": 4, "p25": 1.5, "p75": 6.5}
    assert blue["season"] == {"n_races": 1, "n_passes": 1, "big_drop_share": 0,
                              "median_excess": 1, "p25": 1, "p75": 1}
    assert "2026-10-late" not in blue["races"]
    assert blue["races"]["2026-2-early"]["median_drop_peak_kmh"] is None
    assert blue["races"]["2026-2-early"]["share_300"] == 1
    json.dumps(data, allow_nan=False)


def test_decimal_cutoff_and_pooling_before_rounding(tmp_path):
    first, second = "2026-01-demo", "2026-02-demo"
    below = [7, 8.1, .4, 288]
    write_race(tmp_path, first, driver("Blue", "West", [7, 8.2, .4, 301], [7, 8.3, .4, 303], below))
    write_race(tmp_path, second, driver("Blue", "West", *([below] * 29)))
    team, = season.build_season(2026, tmp_path)["makers"][0]["teams"]
    assert team["races"][first]["big_drop_share"] == 0.667
    assert team["races"][first]["median_drop_peak_kmh"] == 302
    assert team["races"][second]["big_drop_share"] == 0
    assert team["season"]["big_drop_share"] == round(2 / 32, 3)


def test_missing_empty_and_unusable_races(tmp_path):
    (tmp_path / "2026-01-missing").mkdir()
    for number, body in enumerate(["", "  ", "{}", "null", '{"drivers":[]}', '{"slug":'], 2):
        folder = tmp_path / f"2026-{number:02d}-empty"
        folder.mkdir()
        (folder / "battery.json").write_text(body, encoding="utf-8")
    write_race(tmp_path, "2026-08-short", driver("Blue", "West", [2, 8, .5, 301]))
    write_race(tmp_path, "2026-09-invalid", driver("Red", "West", [4, float("nan"), .5, 303],
                                                   [5, 12, .4, float("inf")]))
    data = season.build_season(2026, tmp_path)
    assert data["makers"] == data["races"] == []
    assert data["licence"] == "Data: OpenF1 (CC BY-NC-SA 4.0)"
    json.dumps(data, allow_nan=False)


def test_run_writes_season_file(tmp_path, monkeypatch):
    monkeypatch.setattr(season, "WEB_DATA", tmp_path)
    write_race(tmp_path, "2026-01-demo", driver("Blue", "West", [4, 2, .4, 302]))
    assert season.run(2026) == 0
    data = json.loads((tmp_path / "season-2026.json").read_text(encoding="utf-8"))
    assert data == season.build_season(2026, tmp_path)

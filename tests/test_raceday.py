"""Race-day calendar, completion and review tests. No network or real race files."""
import json
import os

import pytest

from slipstream import model, openf1, raceday
from slipstream.__main__ import main

SESSION = {"year": 2027, "location": "Test", "session_key": 42, "session_name": "Race",
           "date_start": "2027-03-01T10:00:00Z", "date_end": "2027-03-01T12:00:00Z"}
END = model.to_epoch(SESSION["date_end"])
SLUG = "2027-01-test"
RACE = {"slug": SLUG, "name": "Test Grand Prix", "date": "2027-03-01",
        "drivers": [{"code": "AAA", "last_name": "Díaz"}],
        "moments": [{"driver": "AAA", "lap": lap, "label": f"Label {lap}",
                     "confidence": "medium", "why": f"Evidence {lap}"} for lap in range(1, 6)]}


def test_sprint_never_picked_or_counted(monkeypatch):
    def calendar(endpoint, params, **kwargs):
        assert endpoint == "sessions" and params == {"year": 2027, "session_name": "Race"}
        # A sprint can have session_type Race. Even a mixed response must be safe.
        return [dict(SESSION, session_key=i, session_type="Race", session_name=name,
                     date_start=f"2027-03-0{i}T10:00:00Z", date_end=f"2027-03-0{i}T12:00:00Z")
                for i, name in enumerate(["Sprint", "Race", "Sprint"], 1)]

    monkeypatch.setattr(openf1, "get", calendar)
    assert model.session_for_round(2027, 1)["session_key"] == 2
    selected = model.latest_session(2027, END + 3 * 86400)
    assert selected["session_name"] == "Race" and selected["round"] == 1
    with pytest.raises(model.NoFinishedRace):
        model.latest_session(2027, END + 1)


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(raceday, "WEB_DATA", tmp_path / "data")
    monkeypatch.setattr(raceday, "OUT_DIR", tmp_path / "out")
    monkeypatch.setattr(raceday, "MARKERS", tmp_path / "markers")
    monkeypatch.setattr(raceday, "VALIDATION", tmp_path / "VALIDATION.md")
    raceday.VALIDATION.write_text("Next clean test: 2027.\n", encoding="utf-8")
    monkeypatch.setattr(raceday.time, "time", lambda: END + 2701)
    calls = []

    def latest(year, **kwargs):
        assert year == 2027 and kwargs["now_epoch"] == END + 1
        assert kwargs["require_end"] and kwargs["calendar_ttl"] > 0
        return dict(SESSION, round=1)

    def build(year, *, session):
        assert year == 2027 and session == dict(SESSION, round=1)
        calls.append("build")
        path = raceday.WEB_DATA / SLUG / "race.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(RACE))
        return {"slug": SLUG, "race": RACE}

    def evaluate(*, strict):
        calls.append(("evaluate", strict))
        return 1

    monkeypatch.setattr(raceday, "latest_session", latest)
    monkeypatch.setattr(raceday, "build", build)
    monkeypatch.setattr(raceday.season, "run", lambda year: calls.append(("season", year)))
    monkeypatch.setattr(raceday.social, "render_race", lambda slug, video: calls.append((slug, video)))
    monkeypatch.setattr(raceday.evaluate, "run", evaluate)
    return calls


@pytest.mark.parametrize("calendar", [[], [SESSION], [dict(SESSION, date_end=None)]])
def test_no_eligible_race_even_forced(calendar, pipeline, monkeypatch, capsys):
    monkeypatch.setattr(raceday, "latest_session", model.latest_session)
    monkeypatch.setattr(openf1, "get", lambda *args, **kwargs: calendar)
    monkeypatch.setattr(raceday.time, "time", lambda: END + 45 * 60)
    assert raceday.run(2027, force=True) == 0
    assert "45 minutes" in capsys.readouterr().out
    assert not pipeline and not raceday.OUT_DIR.exists()


def test_newer_locked_race_cannot_replace_the_eligible_session(pipeline, monkeypatch):
    later = dict(SESSION, session_key=43, date_start="2027-03-08T10:00:00Z",
                 date_end="2027-03-08T12:00:00Z")
    monkeypatch.setattr(raceday, "latest_session", model.latest_session)
    monkeypatch.setattr(openf1, "get", lambda *args, **kwargs: [SESSION, later])
    monkeypatch.setattr(raceday.time, "time", lambda: END + 7 * 86400 + 10 * 60)
    assert raceday.run(2027) == 0
    assert (SLUG, False) in pipeline


def test_run_summary_skip_and_force(pipeline, capsys):
    args = ["raceday", "--year", "2027"]
    assert main(args) == 0
    expected = ["build", ("season", 2027), (SLUG, False), ("evaluate", False)]
    assert pipeline == expected
    text = (raceday.OUT_DIR / "raceday" / SLUG / "summary.md").read_text(encoding="utf-8")
    assert "Test Grand Prix" in text and "2027-03-01" in text
    for lap in range(1, 6):
        assert f"Díaz (AAA), lap {lap}" in text
        assert f"Label {lap} (medium confidence)" in text and f"Evidence {lap}" in text
    assert "290 km/h" in text and "2027: thresholds not re-checked" in text
    assert "MGU-K 300 kW, 4.5 MJ, 375 kW harvest" in text
    assert text.count("- [ ]") == 4 and "blind second grader" in text and "tests/validation_cases.json" in text
    assert main(args) == 0 and pipeline == expected
    assert "already built" in capsys.readouterr().out
    assert main(args + ["--force"]) == 0 and pipeline == expected * 2


@pytest.mark.parametrize("marker", [None, "bad json", "{}", '{"session_key":42,"built_at":0}',
                                    '{"session_key":77,"built_at":9999999999}'])
def test_missing_invalid_or_old_marker_rebuilds(pipeline, marker):
    folder = raceday.WEB_DATA / SLUG
    folder.mkdir(parents=True)
    (folder / "race.json").write_text("{}")
    if marker is not None:
        raceday.MARKERS.mkdir()
        (raceday.MARKERS / f"{SLUG}.json").write_text(marker)
    assert raceday.run(2027) == 0 and pipeline[0] == "build"


def test_marker_alone_cannot_skip(pipeline):
    raceday.run(2027)
    (raceday.WEB_DATA / SLUG / "race.json").unlink()
    raceday.run(2027)
    assert pipeline.count("build") == 2


def test_interrupted_force_retries_instead_of_skipping(pipeline, monkeypatch):
    raceday.run(2027)

    def failed_render(*args, **kwargs):
        raise OSError("no space")

    with monkeypatch.context() as patch:
        patch.setattr(raceday.social, "render_race", failed_render)
        with pytest.raises(OSError):
            raceday.run(2027, force=True)
    assert raceday.run(2027) == 0
    assert pipeline.count("build") == 3


def test_legacy_index_requires_matching_session_and_post_finish_race_file(pipeline):
    folder = raceday.WEB_DATA / SLUG
    folder.mkdir(parents=True)
    race = folder / "race.json"
    race.write_text("{}")
    index = raceday.WEB_DATA / "index.json"
    index.write_text(json.dumps({"generated_at": "2027-03-02T00:00:00Z",
                                 "races": [{"session_key": 42, "slug": SLUG}]}))
    os.utime(race, (END + 1, END + 1))
    assert raceday.run(2027) == 0 and pipeline == []
    os.utime(race, (END - 1, END - 1))
    assert raceday.run(2027) == 0 and pipeline[0] == "build"


def test_warning_depends_on_heading_and_year(pipeline):
    assert "thresholds" not in raceday.summary(2026, RACE)
    assert "thresholds" in raceday.summary(2028, RACE)
    raceday.VALIDATION.write_text("### First races of 2027\n")
    text = raceday.summary(2027, dict(RACE, moments=[]))
    assert "thresholds" not in text and "No findings" in text and "290 km/h" in text


def test_evaluation_error_does_not_block_review(pipeline, monkeypatch):
    def unavailable(**kwargs):
        raise ValueError("unreadable validation data")

    monkeypatch.setattr(raceday.evaluate, "run", unavailable)
    assert raceday.run(2027) == 0
    assert (raceday.OUT_DIR / "raceday" / SLUG / "summary.md").is_file()


def test_every_summary_starts_with_the_unvalidated_banner():
    text = raceday.summary(2027, dict(RACE, moments=[]))
    first = text.splitlines()[:4]
    assert raceday.UNVALIDATED_BANNER in first

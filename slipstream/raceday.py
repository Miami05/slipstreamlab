"""Prepare one post-race review. Publishing and issue creation are outside this command."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import evaluate, season, social
from .build import OUT_DIR, ROOT, WEB_DATA, build
from .model import NoFinishedRace, latest_session, make_slug, to_epoch

WAIT_SECONDS = 45 * 60
CALENDAR_TTL = 6 * 3600  # Recheck the schedule between runs, even on a restored cache.
VALIDATION = ROOT / "docs" / "VALIDATION.md"
MARKERS = ROOT / ".cache" / "raceday"


def _complete(slug: str, session: dict, marker: Path) -> bool:
    race = WEB_DATA / slug / "race.json"
    if not race.is_file():
        return False
    end = to_epoch(session["date_end"])
    try:
        if marker.exists():
            saved = json.loads(marker.read_text(encoding="utf-8"))
            return saved["session_key"] == session["session_key"] and float(saved["built_at"]) > end
        # Older standalone builds wrote the index last. Its timestamp alone
        # could belong to another race, so also check the file and session.
        index = json.loads((WEB_DATA / "index.json").read_text(encoding="utf-8"))
        return (race.stat().st_mtime > end and to_epoch(index["generated_at"]) > end
                and any(r["slug"] == slug and r["session_key"] == session["session_key"]
                        for r in index["races"]))
    except (FileNotFoundError, ValueError, TypeError, KeyError):
        return False


# Every review issue starts with this: the findings have not passed docs/VALIDATION.md yet.
UNVALIDATED_BANNER = ("> **Unvalidated draft.** These findings have not passed the go-live check in "
                      "docs/VALIDATION.md. They are material to grade, not results to share.")


def summary(year: int, race: dict) -> str:
    lines = [f"# {race['name']} · {race['date']}", "", UNVALIDATED_BANNER, ""]
    if year >= 2027 and not re.search(r"^#{1,6}[ \t]+.*\b2027\b", VALIDATION.read_text(encoding="utf-8"), re.M):
        lines += ["> **2027: thresholds not re-checked for the new energy rules "
                  "(MGU-K 300 kW, 4.5 MJ, 375 kW harvest)**", ""]
    lines += ["Public telemetry has no battery channel. A fading slipstream or the energy rule "
              "that reduces electric power above 290 km/h can look like a low battery.",
              "", "## Findings", ""]
    names = {d["code"]: d["last_name"] for d in race["drivers"]}
    for m in race["moments"]:
        driver = m["driver"]
        lines += [f"- **{names[driver]} ({driver}), lap {m['lap']}** — {m['label']} "
                  f"({m['confidence']} confidence).  ", f"  Why: {m['why']}"]
    if not race["moments"]:
        lines.append("No findings for this race.")
    lines += ["", "## Human / Claude validation", "",
              "- [ ] Collect driver and team quotes for each finding, with source URLs.",
              "- [ ] Verify each quote at the source and check the lap and context.",
              "- [ ] Have a blind second grader assess the same evidence without seeing the first verdicts.",
              "- [ ] Record verdicts and disagreements in `tests/validation_cases.json`.",
              "", "Keep hosting off until `docs/VALIDATION.md` says GO.", ""]
    return "\n".join(lines)


def run(year: int, *, force: bool = False, log=print) -> int:
    cutoff = time.time() - WAIT_SECONDS
    try:
        session = latest_session(year, now_epoch=cutoff, require_end=True, calendar_ttl=CALENDAR_TTL)
    except NoFinishedRace:
        log(f"Skipping {year}: no race finished more than 45 minutes ago.")
        return 0

    slug = make_slug(year, session["round"], session["location"])
    marker = MARKERS / f"{slug}.json"
    if not force and _complete(slug, session, marker):
        log(f"Skipping {slug}: already built after the race ended. Use --force to rebuild.")
        return 0

    # An interrupted run must retry even if build() already updated index.json.
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("{}", encoding="utf-8")
    # Pin --latest to the exact session that passed the unlock check.
    result = build(year, session=session)
    season.run(year)
    social.render_race(slug, video=False)
    try:
        evaluate.run(strict=False)
    except Exception as exc:
        log(f"NOTE: evaluation unavailable ({exc}). Continuing with the review.")

    path = OUT_DIR / "raceday" / slug / "summary.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(summary(year, result["race"]), encoding="utf-8")
    marker.write_text(json.dumps({"session_key": session["session_key"], "built_at": time.time()}),
                      encoding="utf-8")
    log(f"Wrote {path}")
    return 0

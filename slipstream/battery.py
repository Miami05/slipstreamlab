"""Flat-out speed drops for battery.json. Public telemetry has no battery channel."""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median

from . import energy, model

BRAKE_MARGIN_M = 50.0
NOTES = ("A flat-out speed drop can have several causes. A fading slipstream and the rule "
         "that cuts electric power above 290 km/h can look like the battery running low.")

# OpenF1 spells Haas in full. The reported Alpine rename is unverified.
# Check the exact aliases in engines_2027.json against OpenF1 team_name at round 1.
TEAM_NAMES = {"Haas F1 Team": "Haas"}


def load_engines(year: int) -> dict[str, str]:
    path = Path(__file__).with_name(f"engines_{year}.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"  NOTE: engine maker unknown for {year}")
        return {}


def build(rd: model.RaceData, race: dict, ctx: dict, gaps: dict, track: list) -> dict | None:
    """Reuse the energy detector's quality gate, lap traces and straight boundaries."""
    if ctx.get("skipped"):
        return None

    year = rd.session.get("year")
    engines = load_engines(year)
    notes = NOTES if engines else f"{NOTES} Note: engine maker unknown for {year}."
    drivers = {}
    for d in race["drivers"]:
        team = d["team"]
        findings = [{key: m[key] for key in ("kind", "lap", "label", "confidence")}
                    for m in race["moments"] if m["driver"] == d["code"] and m["kind"] != "tyre_wear"]
        drivers[d["number"]] = {
            "code": d["code"], "name": d["last_name"], "team": team, "colour": d["color"],
            "engine": engines.get(TEAM_NAMES.get(team, team), "unknown"),
            "stints": [], "findings": findings, "dropped_close_laps": 0, "laps": {},
        }
    for st in rd.stints.sort_values("lap_start").itertuples():
        if st.driver_number in drivers:
            drivers[st.driver_number]["stints"].append([st.lap_start, st.lap_end, st.compound])

    falls = {s.idx: [] for s in ctx["straights"]}
    for row in rd.laps.itertuples():
        dn, lap = row.driver_number, row.lap_number
        # Energy keeps blue-flag traces for clipping. The map uses only fully clean laps.
        if dn not in drivers or not model.analysis_lap(row):
            continue
        tr = ctx["traces"].get((dn, lap))
        if tr is None:
            continue
        driver = drivers[dn]
        if gaps.get((dn, lap), math.inf) < 1.0:
            driver["dropped_close_laps"] += 1
            continue
        # Re-measure with the map's fixed distance margin, leaving race findings unchanged.
        margin = BRAKE_MARGIN_M / tr["dist"][-1]
        passes = []
        for s in ctx["straights"]:
            clip = energy.clip_feature(tr, s, brake_margin=margin)
            if not clip:
                continue
            fall, x, speed = clip["fall"], clip["peak_x"], clip["peak_speed"]
            if not all(map(math.isfinite, (fall, x, speed))):
                continue
            # clip_feature allows a short run-up before the field's straight start.
            passes.append([s.idx, round(fall), round(max(0.0, min(x, 1.0)), 2), round(speed)])
            falls[s.idx].append(fall)
        if passes:
            driver["laps"][str(lap)] = passes

    straights = []
    for s in ctx["straights"]:
        values = falls[s.idx]
        straights.append({"idx": s.idx, "fs": s.fs, "fb": s.fb, "length_m": round(s.length_m),
                          "field_median_fall": round(median(values), 1) if values else None})
    return {"version": 1, "slug": race["slug"], "name": race["name"],
            "licence": "Data: OpenF1 (CC BY-NC-SA 4.0)", "notes": notes,
            "track": track, "straights": straights, "drivers": list(drivers.values())}

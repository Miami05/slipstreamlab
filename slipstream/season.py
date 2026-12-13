"""Compare flat-out speed drops using only the retained passes in battery.json."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles

WEB_DATA = Path(__file__).resolve().parent.parent / "web" / "data"
LICENCE = "Data: OpenF1 (CC BY-NC-SA 4.0)"
NOTES = ("Public data gives about 4 samples a second and has no battery channel. "
         "Car setup, slipstream and the 290 km/h rule also change the numbers. "
         "Honda and Audi have one team each.")


def _spread(values: list[float]) -> dict:
    if len(values) == 1:
        low = centre = high = values[0]
    else:
        low, centre, high = quantiles(values, n=4, method="inclusive")
    # The input baselines have one decimal place. Keep interpolated quartiles exact.
    return {"median_excess": round(centre, 4), "p25": round(low, 4), "p75": round(high, 4)}


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value)


def _race_teams(data: dict):
    baselines = {s["idx"]: s["field_median_fall"] for s in data.get("straights") or []
                 if _finite(s.get("length_m")) and s["length_m"] >= 500
                 and _finite(s.get("field_median_fall"))}
    if not baselines:
        return
    passes = defaultdict(list)
    colours = {}
    for driver in data.get("drivers") or []:
        key = (driver.get("engine") or "unknown", driver["team"])
        colours[key] = driver.get("colour")
        for lap in (driver.get("laps") or {}).values():
            for idx, fall, _, peak in lap:
                if idx in baselines and _finite(fall) and _finite(peak):
                    baseline = baselines[idx]
                    excess = fall - baseline
                    if _finite(excess):
                        passes[key].append((excess, peak, fall >= baseline + 6))

    for key, rows in passes.items():
        drops = [peak for _, peak, big_drop in rows if big_drop]
        yield key, colours[key], len(drops), {
            "n_passes": len(rows),
            "big_drop_share": round(len(drops) / len(rows), 3),
            **_spread([excess for excess, _, _ in rows]),
            "median_drop_peak_kmh": median(drops) if drops else None,
            "share_300": sum(peak >= 300 for _, peak, _ in rows) / len(rows),
        }


def build_season(year: int, web_data: Path = WEB_DATA) -> dict:
    races = []
    teams = {}
    drop_counts = Counter()
    for path in sorted(Path(web_data).glob(f"{year}-*/battery.json")):
        slug = path.parent.name
        number = slug.split("-")[1]
        if not number.isdigit():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            # A race build may still be writing or removing this optional file.
            continue
        if not isinstance(data, dict):
            continue
        rows = list(_race_teams(data))
        if not rows:
            continue
        races.append({"slug": slug, "round": int(number), "name": data.get("name") or slug,
                      "longest_straight_m": max(s["length_m"] for s in data["straights"]
                                                if _finite(s.get("length_m")))})
        for key, colour, n_drops, stats in rows:
            entry = teams.setdefault(key, {"team": key[1], "colour": colour, "races": {}})
            entry["races"][slug] = stats
            drop_counts[key] += n_drops

    groups = defaultdict(list)
    for key, team in sorted(teams.items()):
        race_stats = team["races"].values()
        n_passes = sum(race["n_passes"] for race in race_stats)
        # The spread still gives each race equal weight.
        medians = [race["median_excess"] for race in race_stats]
        team["season"] = {"n_races": len(medians), "n_passes": n_passes,
                          "big_drop_share": round(drop_counts[key] / n_passes, 3),
                          **_spread(medians)}
        groups[key[0]].append(team)
    return {"version": 1, "year": year, "licence": LICENCE, "notes": NOTES,
            "races": sorted(races, key=lambda r: r["round"]),
            "makers": [{"engine": name, "teams": rows} for name, rows in groups.items()]}


def run(year: int, log=print) -> int:
    data = build_season(year, WEB_DATA)
    path = WEB_DATA / f"season-{year}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    log(f"Wrote {path.name} for {len(data['races'])} races and {len(data['makers'])} engine makers.")
    return 0

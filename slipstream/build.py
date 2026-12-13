"""Build the JSON files for one race (see docs/DATA_CONTRACT.md)."""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import compare as cmp
from . import battery, conditions, energy, model, openf1, powercut, story, tyres, validate, whatif

ROOT = Path(__file__).resolve().parent.parent
WEB_DATA = ROOT / "web" / "data"
OUT_DIR = ROOT / "out"

MAX_MOMENTS = 6
KIND_CAP = {"battery_low": 3, "energy_saving": 2, "tyre_wear": 3, "power_cut": 1}
LOW_KIND_CAP = 2          # low-confidence fill-ins: at most this many per kind, counted among themselves
PER_DRIVER_CAP = 2
REF_SCORE = {"battery_low": 25.0, "energy_saving": 1.5, "tyre_wear": 1.5, "power_cut": 25.0}
CONF_RANK = {"high": 2, "medium": 1, "low": 0}


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(f"not JSON serialisable: {type(o)}")


def write_json(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, default=_json_default, allow_nan=False, separators=(",", ":"))
    path.write_text(text)
    return len(text.encode())


# ----------------------------------------------------------------------------
# Moments
# ----------------------------------------------------------------------------

def _pick_comparison(rd, ctx, f, measure=None, mine=None) -> tuple[int | None, bool]:
    """Teammate first, then nearest in the standings, who had a clean lap there.

    A car that did the same thing (>= half the driver's loss) is no useful
    comparison: skip it. If the teammate did the same, say so (shared cause).

    measure(driver) -> the comparison car's number, measured the same way as `mine`
    (for battery moments: the speed drop inside the shaded zone of the plotted chart,
    so the caption can never contradict the picture). Without it the detection
    features are used.
    """
    feats, traces = ctx["feats"], ctx["traces"]
    key, fld = ("clip", "fall") if f.kind == "battery_low" else ("lift", "lift_s")
    if mine is None:
        mine = feats[(f.driver, f.lap, f.straight)][key][fld]
    mate = rd.teammate(f.driver)
    pos = {d: p for d, p in model.results_table(rd)}
    order = ([mate] if mate is not None else []) + sorted(
        [d for d in rd.drivers.index if d != f.driver and d != mate],
        key=lambda d: abs(pos.get(d, 99) - pos.get(f.driver, 99)))
    mate_similar = False
    for d in order:
        if (d, f.lap) not in traces:
            continue
        if f.kind == "energy_saving":
            r = rd.lap_row(d, f.lap)
            if r is not None and getattr(r, "blue", False):
                continue                # lifted for a blue flag: his lift is not "normal"
        if measure is not None:
            o = measure(d)
            if o is None:               # no usable chart line for this car
                continue
        else:
            oo = feats.get((d, f.lap, f.straight), {}).get(key)
            o = oo[fld] if oo else None
        if o is not None and o >= 0.5 * mine:
            mate_similar = mate_similar or d == mate
            continue
        return int(d), mate_similar
    return None, mate_similar


def zone_drop(points, zone) -> float | None:
    """Speed lost inside the shaded zone of a speed chart: highest speed in the zone minus the
    lowest speed after it (km/h). Measured on the exact points that are drawn."""
    if not points or not zone:
        return None
    ys = [y for x, y in points if zone[0] <= x <= zone[1]]
    if len(ys) < 3:
        return None
    pk = max(range(len(ys)), key=lambda i: ys[i])
    return float(ys[pk] - min(ys[pk:]))


def _speed_series(rd, ctx, dn, lap, s):
    tr = ctx["traces"].get((dn, lap))
    if tr is None:
        return None
    span = max(s.fb - s.fs, 1e-6)
    m = (tr["frac"] >= s.fs) & (tr["frac"] <= s.fb)
    if m.sum() < 8:
        return None
    x = (tr["frac"][m] - s.fs) / span
    sp = tr["speed"][m]
    # Stop each line where THAT driver starts braking (brake on, or throttle clearly lifted after the
    # fastest point). Otherwise a driver who brakes a little earlier than the field's usual braking
    # point shows a steep drop that is just braking, and the chart contradicts the caption.
    brake = np.asarray(tr["brake"])[m] > 0
    lift = np.asarray(tr["throttle"])[m] < 50
    peak = int(np.argmax(sp))
    stop = next((k for k in range(peak + 1, len(sp)) if brake[k] or lift[k]), len(sp))
    x, sp = x[:stop], sp[:stop]
    if len(x) < 8:
        return None
    grid = np.linspace(x.min(), x.max(), 100)
    y = np.interp(grid, x, sp)
    return [[round(float(a), 4), round(float(b), 1)] for a, b in zip(grid, y)]


def chart_why(why: str, f, value: float) -> str:
    """`why` quotes the detector's own numbers; show the chart-measured drop everywhere, and measure the
    "more than usual" excess against the same usual drop (detector's drop minus detector's excess), or the
    excess could be larger than the drop itself."""
    why = why.replace(f"fell {f.detail['value']:.0f} km/h", f"fell {value:.0f} km/h", 1)
    usual = f.detail["value"] - f.score
    return why.replace(f"({f.score:.0f} km/h more than usual", f"({max(value - usual, 0.0):.0f} km/h more than usual", 1)


def rc_failed_whatif() -> dict:
    """whatif.json when race control is missing: every safety-car stop would look like a green-flag stop."""
    return {"pit_loss_s": 0.0, "drivers": {}, "unavailable": "The “what if?” is not available for this race: "
            "the race-control flags could not be loaded, so stops under a safety car cannot be told from normal ones."}


def _energy_moment(rd, ctx, f):
    s = ctx["straights"][f.straight]
    feats = ctx["feats"]
    me = feats[(f.driver, f.lap, f.straight)]
    last = rd.drivers.loc[f.driver, "last_name"]
    my_pts = _speed_series(rd, ctx, f.driver, f.lap, s)
    if not my_pts:
        return None
    if f.kind == "battery_low":
        c = me["clip"]
        zone = [round(min(c["peak_x"], c["end_x"]), 3), round(max(c["peak_x"], c["end_x"]), 3)]
        zone[1] = max(zone[1], zone[0] + 0.01)
        # Caption numbers are measured on the plotted lines inside the shaded zone.
        value = zone_drop(my_pts, zone)
        if value is None:
            value = c["fall"]
        other, mate_similar = _pick_comparison(
            rd, ctx, f, mine=value,
            measure=lambda d: zone_drop(_speed_series(rd, ctx, d, f.lap, s), zone))
        other_pts = _speed_series(rd, ctx, other, f.lap, s) if other else None
        other_value = zone_drop(other_pts, zone) if other_pts else None
        if other is not None and other_value is None:
            other = None
    else:
        l = me["lift"]
        zone = [round(min(l["coast_x"], l["brake_x"]), 3), round(max(l["coast_x"], l["brake_x"]), 3)]
        zone[1] = max(zone[1], zone[0] + 0.01)
        value, other_value = l["lift_s"], None
        other, mate_similar = _pick_comparison(rd, ctx, f)
        other_pts = _speed_series(rd, ctx, other, f.lap, s) if other else None
        if other is not None and not other_pts:
            other = None
    y_label = "Speed (km/h)"
    conf, why = f.confidence, f.why
    if mate_similar:
        conf = "medium" if conf == "high" else conf
        why += ("; his teammate lost speed in the same place, so the cause may be shared" if f.kind == "battery_low"
                else "; his teammate coasted there too, so the cause may be shared")
    if f.kind == "battery_low":
        # `why` quotes the detector's own number; show the same (chart-measured) number everywhere
        why = chart_why(why, f, value)
    kind = "power_cut" if f.detail.get("power_cut") else f.kind     # a sustained loss is a car problem, not a battery
    texts = story.speed_moment(kind, last, f.lap, value, f.score,
                               rd.drivers.loc[other, "last_name"] if other else None, other_value,
                               persistent=bool(f.detail.get("persistent")))
    series = [{"driver": rd.code(f.driver), "points": my_pts}]
    if other:
        series.append({"driver": rd.code(other), "points": other_pts})
    chart = {"type": "speed", "title": texts["chart_title"], "x_label": "Along the straight →",
             "y_label": y_label, "zone": zone, "zone_label": texts["zone_label"], "series": series}
    return {"driver": f.driver, "lap": f.lap, "kind": kind, "confidence": conf, "why": why,
            "chart": chart, "caption": texts["caption"], "other": other, "texts": texts,
            "norm": f.score / REF_SCORE[kind]}


def _wear_moment(rd, df, f):
    a, b = f.detail["stint_laps"]
    rival, mate_slowed = tyres.pick_rival(rd, df, f.driver, a, b, from_lap=f.lap, rise=f.score)
    conf, why = f.confidence, f.why
    if mate_slowed:
        conf = "low" if conf == "low" else "medium"
        why += "; his teammate slowed down in the same way, so the cause may be shared"
    series = [{"driver": rd.code(d), "points": pts[:200]} for d, pts in tyres.wear_chart(rd, df, f, rival)]
    if not series or len(series[0]["points"]) < 2:
        return None
    last = rd.drivers.loc[f.driver, "last_name"]
    texts = story.wear_moment(last, f.lap, f.score, a, b)
    chart = {"type": "laptime", "title": texts["chart_title"], "x_label": "Lap",
             "y_label": "Lap time, fuel-adjusted (s) · higher = slower",
             "zone": [float(f.lap), float(b)], "zone_label": texts["zone_label"], "series": series}
    return {"driver": f.driver, "lap": f.lap, "kind": "tyre_wear", "confidence": conf, "why": why,
            "chart": chart, "caption": texts["caption"], "other": rival, "texts": texts,
            "norm": f.score / REF_SCORE["tyre_wear"]}


def mark_car_ahead(cands: list[dict]) -> None:
    """The finding's own text says a car close ahead can explain it: then the label leads with that
    (Zandvoort Hamilton, Madrid Antonelli, Baku Bearman 2026 were all traffic)."""
    for m in cands:
        if m["kind"] in story.CAR_AHEAD_LABEL and any(k in m["why"] for k in story.CAR_AHEAD_MARKERS):
            m["label"] = story.CAR_AHEAD_LABEL[m["kind"]]


def mark_lapped(rd, cands: list[dict]) -> None:
    """A speed drop on a lap where he was shown a blue flag: moving aside for the leader looks the same."""
    if "blue" not in rd.laps:
        return
    blue = {(int(d), int(l)) for d, l, b in zip(rd.laps.driver_number, rd.laps.lap_number, rd.laps.blue) if b}
    for m in cands:
        if m["kind"] == "battery_low" and (int(m["driver"]), int(m["lap"])) in blue:
            m["label"] = story.LAPPED_LABEL
            m["why"] += "; he was being lapped (blue flag) on this lap, so moving aside for the leader can explain it"




def contact_laps(rd, dn: int) -> list[int]:
    """The driver's own laps on which race control noted an incident between him and another car."""
    rc = getattr(rd, "rc", None)
    if rc is None or len(rc) == 0 or "message" not in rc:
        return []
    code = rd.code(dn)
    msg = rc["message"].astype(str).str.upper()
    # contact = a collision is named, or the incident names no other offence ("... UNDER INVESTIGATION")
    offence = msg.str.split(" - ", n=1).str[1].fillna("").str.replace(r"\(\d{2}:\d{2}:\d{2}\)", "", regex=True).str.strip()
    sel = rc[msg.str.contains("INCIDENT INVOLVING CARS", regex=False)
             & msg.str.contains(f"{int(dn)} ({code})", regex=False)
             & (msg.str.contains("COLLISION", regex=False) | (offence == ""))
             & ~msg.str.contains("REVIEWED|NO FURTHER|DECISION|PENALTY SERVED", regex=True)]
    laps = []
    for r in sel.itertuples():
        ep = getattr(r, "epoch", None)
        lap = _lap_at(rd, dn, float(ep)) if ep is not None and np.isfinite(ep) else None
        if lap is not None:
            laps.append(lap)
    return sorted(set(laps))


def mark_contact(rd, cands: list[dict]) -> None:
    """Contact with another car before the finding: damage is a likely cause (Spa Piastri, Baku Lawson 2026)."""
    for m in cands:
        if m["kind"] not in story.CAR_AHEAD_LABEL:
            continue
        before = [l for l in contact_laps(rd, m["driver"]) if l <= int(m["lap"])]
        if before:
            lap = before[-1]
            m["label"] = story.contact_label(m["kind"], lap)
            m["why"] += f"; race control noted an incident between him and another car on lap {lap}, so damage may be the cause"
            if m["confidence"] == "high":
                m["confidence"] = "medium"


def mark_retirements(rd, cands: list[dict], within: int = story.RETIRED_WITHIN_LAPS) -> None:
    """A driver who retired within `within` laps after a finding probably had a car problem.

    Lap times and speed traces cannot tell a failing car from worn tyres or an empty battery, but a
    retirement soon after can. The label then names the retirement instead of the guessed cause.
    (Race-control messages were checked too: they never name mechanical trouble.)
    """
    res = rd.result
    for m in cands:
        if m["kind"] not in story.RETIRED_LEAD:
            continue
        row = res[res.driver_number == m["driver"]]
        if not len(row) or not bool(row.iloc[0].get("dnf")):
            continue
        last = model.as_int(row.iloc[0].get("number_of_laps"))
        if 0 <= last - int(m["lap"]) <= within:
            m["label"] = story.retired_label(m["kind"], last)
            m["why"] += f"; he retired after lap {last}, so a problem with the car is the more likely cause"
            m["caption"] += f" He retired after lap {last}, so a problem with the car is the more likely cause."


def select_moments(cands: list[dict]) -> list[dict]:
    ranked = sorted(cands, key=lambda m: (-CONF_RANK[m["confidence"]], -m["norm"]))
    # prefer fewer honest moments: low-confidence ones only fill in when there is little else
    if sum(1 for m in ranked if m["confidence"] != "low") >= 3:
        ranked = [m for m in ranked if m["confidence"] != "low"]
    chosen, per_kind, per_driver = [], {}, {}
    for m in ranked:
        if len(chosen) >= MAX_MOMENTS:
            break
        # per-kind caps: confident moments up to KIND_CAP, low-confidence fill-ins up to LOW_KIND_CAP
        # (counted among themselves, so they can never crowd the page with one kind)
        low = m["confidence"] == "low"
        key = (m["kind"], low)
        kind_full = per_kind.get(key, 0) >= (min(LOW_KIND_CAP, KIND_CAP[m["kind"]]) if low else KIND_CAP[m["kind"]])
        if kind_full or per_driver.get(m["driver"], 0) >= PER_DRIVER_CAP:
            continue
        if any(c["driver"] == m["driver"] and c["kind"] == m["kind"] for c in chosen):
            continue
        chosen.append(m)
        per_kind[key] = per_kind.get(key, 0) + 1
        per_driver[m["driver"]] = per_driver.get(m["driver"], 0) + 1
    return chosen


# ----------------------------------------------------------------------------
# Main build
# ----------------------------------------------------------------------------

def winning_margin(result: pd.DataFrame) -> float | None:
    """Seconds between P1 and P2, or None when it is not a plain number.

    gap_to_leader holds strings such as "+1 LAP" for a lapped runner-up and None for
    missing values, so it is coerced instead of passed to np.isfinite.
    """
    p2 = result[result.position == 2]
    if not len(p2) or "gap_to_leader" not in p2:
        return None
    g = pd.to_numeric(pd.Series([p2.gap_to_leader.iloc[0]]), errors="coerce").iloc[0]
    return float(g) if pd.notna(g) and np.isfinite(g) else None


def pick_compare_lap(rd, a: int, b: int, start: int, last: int) -> int | None:
    """First lap in [start, last] on which both drivers have a clean racing lap, else None.

    (A tyre-wear moment names a rival who was clean over the stint, but he may have been
    in the pits on that very lap: a racing lap must never be compared with a pit lap.)
    """
    for lap in range(int(start), int(last) + 1):
        ra, rb = rd.lap_row(a, lap), rd.lap_row(b, lap)
        if ra is None or rb is None:
            continue
        if model.usable_lap(ra) and model.usable_lap(rb) and np.isfinite(ra.dur) and np.isfinite(rb.dur):
            return lap
    return None


def _lap_at(rd, dn: int, epoch: float | None) -> int | None:
    """The driver's lap number that contains `epoch` (the last lap if it is after the finish)."""
    if epoch is None:
        return None
    laps = rd.laps[rd.laps.driver_number == dn].sort_values("lap_number")
    if laps.empty:
        return None
    started = laps[laps.t0 <= epoch]
    return int(started.lap_number.iloc[-1]) if len(started) else int(laps.lap_number.iloc[0])


def build(year: int, rnd: int | None = None, latest: bool = False, out_root: Path | None = None,
          log=print, refresh: bool = False, *, session: dict | None = None) -> dict:
    """Build a round, the latest race or a session already selected by raceday.

    refresh=True ignores the OpenF1 disk cache for this race and refills it.
    """
    with openf1.refreshing(refresh):
        if session is None:
            session = model.latest_session(year) if latest else model.session_for_round(year, rnd)
        return _build(year, session, out_root, log)


def _build(year, session, out_root, log) -> dict:
    t_start = time.time()
    out_root = out_root or WEB_DATA
    rnd = session["round"]
    location = session["location"]
    slug = model.make_slug(year, rnd, location)
    name = model.meeting_name(session["meeting_key"], f"{location} Grand Prix")
    log(f"Building {slug} ({name}), session {session['session_key']}")

    rd = model.load_race(session)
    results = model.results_table(rd)
    starters = [dn for dn in rd.drivers.index
                if dn in {d for d, _ in results}]
    notes = []

    # --- detection ----------------------------------------------------------
    gaps = energy.gap_ahead_table(rd)
    e_findings, ctx = energy.detect(rd, gaps=gaps, traffic=rd.traffic)
    if ctx.get("skipped"):
        notes.append(f"energy detection skipped: {ctx['skipped']}")
    cuts = powercut.apply(rd, e_findings, ctx, rd.traffic)
    for pc in cuts.values():
        notes.append(f"{rd.code(pc.driver)}: slower than his teammate by {abs(pc.vs_mate):.0f} km/h on "
                     f"{pc.share:.0%} of clean laps from lap {pc.start_lap} (power loss)")
    if not powercut.ENABLED:
        notes.append("sustained power-loss check (against the teammate) is switched off (powercut.ENABLED = False)")
    elif rd.traffic is None:
        notes.append("no intervals data: sustained power loss cannot be judged (tow laps cannot be left out)")
    elif not cuts:
        notes.append("no sustained power loss (against the teammate) found for any driver")
    if rd.weather is None:
        notes.append("no weather data: rain is read from rain tyres and field pace only")
    if rd.traffic is None:
        notes.append("no intervals data: traffic is not checked (old lap-timestamp proxy only)")
    notes.extend(n for n in rd.notes if n not in notes)
    df = tyres.clean_laps(rd)
    fits = tyres.stint_fits(df)
    w_findings = tyres.detect_wear(rd, df, fits)

    cands = []
    for f in e_findings:
        m = _energy_moment(rd, ctx, f)
        if m:
            cands.append(m)
    for f in w_findings:
        m = _wear_moment(rd, df, f)
        if m:
            cands.append(m)
    if rd.rc_failed:
        for m in cands:
            m["confidence"] = "low"        # flags unknown: safety-car / yellow / blue-flag laps were not left out
            m["why"] += "; race-control flags were unavailable, so safety-car and yellow-flag laps could not be left out"
    mark_car_ahead(cands)
    mark_lapped(rd, cands)
    mark_contact(rd, cands)
    mark_retirements(rd, cands)          # last: a retirement names the car, whatever came before
    chosen = select_moments(cands)

    # --- race.json ----------------------------------------------------------
    drivers = [{"number": int(dn), "code": rd.drivers.loc[dn, "code"],
                "last_name": rd.drivers.loc[dn, "last_name"], "team": rd.drivers.loc[dn, "team"],
                "color": rd.drivers.loc[dn, "color"]} for dn in sorted(starters)]
    moments = []
    for i, m in enumerate(chosen, 1):
        caption = m["caption"] + (" We are not very sure about this one." if m["confidence"] == "low" else "")
        moments.append({"id": f"m{i}", "driver": rd.code(m["driver"]), "lap": int(m["lap"]),
                        "lap_label": f"Lap {m['lap']}", "kind": m["kind"], "label": m.get("label") or story.KIND_LABEL[m["kind"]],
                        "confidence": m["confidence"], "why": m["why"], "chart": m["chart"],
                        "caption": caption})
    sc_laps = rd.safety_car_laps()
    win_dn = results[0][0]
    gap = winning_margin(rd.result)
    win_rain = conditions.rain_laps_of(rd, win_dn)
    head = story.headline(rd.drivers.loc[win_dn, "last_name"], gap, sc_laps, len(moments),
                          vsc_laps=rd.safety_car_laps("VSC"), rain_laps=win_rain, total_laps=rd.total_laps,
                          red_laps=rd.safety_car_laps("RED"),
                          red_abandoned_lap=_lap_at(rd, win_dn, rd.red_abandoned_epoch),
                          n_low=sum(1 for m in moments if m["confidence"] == "low"))
    date = model.local_date(session)          # the circuit's local date, not the UTC one
    race = {"slug": slug, "name": name, "location": location, "date": date,
            "total_laps": rd.total_laps, "drivers": drivers,
            "results": [{"code": rd.code(dn), "position": pos} for dn, pos in results],
            "safety_car_laps": sc_laps, "headline": head, "moments": moments}

    # --- whatif.json --------------------------------------------------------
    # the what-if uses every clean lap as before (rain / blue-flag laps are only left out of the findings)
    if rd.rc_failed:
        # Without race control every safety-car stop would look like a green-flag stop: no what-if at all.
        wi = rc_failed_whatif()
        pit_method = "skipped (no race control)"
        notes.append("what-if skipped: race control (safety-car flags) unavailable")
    else:
        df_wi = tyres.clean_laps(rd, analysis=False)
        wi = whatif.run(rd, df_wi, tyres.stint_fits(df_wi))
        pit_method = wi.pop("_pit_loss_method")
        wi["drivers"] = {c: d for c, d in wi["drivers"].items() if c in {x["code"] for x in drivers}}

    # --- compare.json -------------------------------------------------------
    pairs = []
    want = []
    for m in chosen:
        if m.get("other") is None:
            continue
        if m["kind"] == "tyre_wear":
            last_lap = m["chart"]["zone"][1]
            lap = pick_compare_lap(rd, m["driver"], m["other"], m["lap"], last_lap)
        else:
            lap = m["lap"]       # energy moments only pick rivals who have a clean trace on this lap
        if lap:
            want.append((m["driver"], m["other"], lap))
            break
    if len(results) >= 2:
        a, b = results[0][0], results[1][0]
        lap = cmp.best_common_lap(rd, a, b)
        if lap:
            want.append((a, b, lap))
    seen = set()
    for a, b, lap in want:
        key = (frozenset((a, b)), lap)
        if key in seen:
            continue
        seen.add(key)
        pair = cmp.build_pair(rd, a, b, lap)
        if pair:
            pair.pop("_advantage", None)
            pairs.append(pair)
    compare_obj = {"pairs": pairs}

    # Reuse the exact comparison outline without requesting more location data.
    battery_obj = battery.build(rd, race, ctx, gaps, pairs[0]["track"] if pairs else [])

    # --- validate, then write ----------------------------------------------
    validate.validate_race(race)
    validate.validate_whatif(wi)
    validate.validate_compare(compare_obj)
    validate.validate_cross(race, wi, compare_obj)
    _text_checks(race, compare_obj)

    folder = out_root / slug
    sizes = {
        "race.json": write_json(folder / "race.json", race),
        "whatif.json": write_json(folder / "whatif.json", wi),
        "compare.json": write_json(folder / "compare.json", compare_obj),
    }
    if battery_obj is None:
        notes.append(f"battery.json skipped: {ctx['skipped']}")
        (folder / "battery.json").unlink(missing_ok=True)
    else:
        sizes["battery.json"] = write_json(folder / "battery.json", battery_obj)
    _write_social_extras(slug, race, chosen, rd)
    index_entry = {"slug": slug, "session_key": int(session["session_key"]), "year": int(year),
                   "round": int(rnd), "name": name, "location": location,
                   "date": date, "has_compare": bool(pairs)}
    _merge_index(out_root, index_entry)

    secs = time.time() - t_start
    log(f"  drivers {len(drivers)}, laps {rd.total_laps}, safety-car laps {sc_laps or 'none'}")
    log(f"  pit loss {wi['pit_loss_s']} s ({pit_method}); what-if drivers: {', '.join(wi['drivers']) or 'none'}")
    for m in moments:
        log(f"  {m['id']}: {m['driver']} lap {m['lap']} {m['kind']} [{m['confidence']}] - {m['why']}")
    if not moments:
        log("  no moments found")
    log(f"  compare pairs: {[(p['a'], p['b'], p['lap']) for p in pairs]}")
    for n in notes:
        log(f"  NOTE: {n}")
    log("  files: " + ", ".join(f"{k} {v/1024:.0f} KB" for k, v in sizes.items()) + f"  ({secs:.0f} s)")
    return {"slug": slug, "race": race, "whatif": wi, "compare": compare_obj, "battery": battery_obj, "sizes": sizes,
            "seconds": secs, "notes": notes}


def _text_checks(race, compare_obj) -> None:
    """User-facing text must be jargon-free and never use bare driver codes."""
    codes = [d["code"] for d in race["drivers"]]
    texts = [race["headline"]["title"], race["headline"]["text"]]
    for m in race["moments"]:
        texts += [m["label"], m["why"], m["caption"], m["chart"]["title"], m["chart"]["zone_label"],
                  m["chart"]["x_label"], m["chart"]["y_label"]]
    texts += [p["summary"] for p in compare_obj["pairs"]]
    bad = [f"cause not hedged (needs 'probably'/'likely'): {m['label']!r}" for m in race["moments"]
           if not story.is_hedged(m["label"])]
    bad += [f"cause not hedged: {m['caption']!r}" for m in race["moments"]
            if not story.is_hedged(m["caption"])]
    for t in texts:
        bad += [f"{h!r} in {t!r}" for h in story.banned_hits(t)]
        bad += [f"code {c} in {t!r}" for c in story.bare_codes(t, codes)]
    if bad:
        raise validate.ValidationError("user-facing text", bad)


def _write_social_extras(slug, race, chosen, rd) -> None:
    extras = {}
    for i, m in enumerate(chosen, 1):
        extras[f"m{i}"] = m["texts"]
    write_json(OUT_DIR / slug / "social.json", extras)


def _merge_index(out_root: Path, entry: dict) -> None:
    path = out_root / "index.json"
    races = []
    if path.exists():
        try:
            races = json.loads(path.read_text()).get("races", [])
        except (json.JSONDecodeError, AttributeError):
            races = []
    races = [r for r in races if r.get("slug") != entry["slug"]] + [entry]
    races.sort(key=lambda r: (r["date"], r["round"]), reverse=True)
    obj = {"generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "races": races}
    validate.validate_index(obj)
    write_json(path, obj)

# Plan: battery map + engine-maker season page

Status: plan (2026-12-13). Goal: show where each car ran out of electric power in a race, and compare the five
engine makers across the 2026 season. Differs from existing tools (Towline: live/replay map; a GitHub project:
qualifying laps only; TracingInsights: raw telemetry, no battery view) by covering races per stint, adding a
season-long engine-maker comparison, and linking each map to the plain-English finding and post-race quote.

## What we measure (already in `slipstream/energy.py`)
For every clean lap and every detected straight, `clip_feature` gives: `fall` (km/h lost after the speed peak
while flat out), `peak_x` (where the speed peaked, 0-1 along the straight from its start to the braking point),
`peak_speed`, `end_speed`. Clipping = speed peaks and then falls while the driver stays flat out; in 2026 that is
mostly the battery running out (4 MJ usable, ~11 s at 350 kW) but can also be an engine power cut or slipstream
loss. Always label it "lost power", never "battery empty".

## 1. Pipeline: `web/data/<slug>/battery.json` (new, written by build)
```
{ "version": 1,
  "track": [[x, y], ...],                 # same outline as compare.json (reuse its code)
  "straights": [{ "idx": 0, "fs": 0.81, "fb": 0.97, "length_m": 1100,
                  "field_median_fall": 6.0 }],   # circuit baseline (median fall of all clean laps)
  "drivers": [{ "code": "LEC", "name": "Leclerc", "team": "Ferrari", "colour": "#e8002d", "engine": "Ferrari",
                "laps": { "54": [[straight_idx, fall_kmh, peak_x], ...], ... } }],
  "stints": { "LEC": [[1, 18, "MEDIUM"], [19, 58, "HARD"]] },
  "findings": [{ "driver": "LEC", "lap": 54, "kind": "battery_low", "label": "...", "confidence": "medium" }] }
```
- Only clean laps (`model.analysis_lap`), fall rounded to 1 km/h, peak_x to 0.01. Target < 150 KB per race.
- Skip the file when telemetry quality is too low (same rule as energy findings; Budapest).
- Documented in `docs/DATA_CONTRACT.md`. Tests: shape, rounding, skip rule, no NaN.

## 2. Page `battery.html` "Where the power ran out"
- Track map: each straight drawn from where the speed peaked to the braking point, coloured by speed lost
  (quiet grey < field median + 6 km/h; then one accent ramp). A lap slider and a "whole stint" toggle
  (stint view = median fall per straight over the stint's clean laps).
- Pick one driver, optionally a second to compare (two small maps side by side, or overlaid in two colours).
- Under the map: plain-English line ("On lap 54 Leclerc lost 30 km/h at the end of the back straight, 20 more
  than usual"), and when a finding exists for that driver near that lap, link it ("See the finding").
- Same unslop direction as the other pages: quiet chrome, the map is the moment, mono numbers, confidence tag.
- Nav gets a 4th item. Works with `?data=sample` (add a small sample battery.json).

## 3. Season page `season.html` "Engine makers, all season"
- Built by `python -m slipstream season --year 2026` from every built race → `web/data/season-2026.json`.
- Per engine maker and race: share of clean straight passes with fall >= field median + 6 km/h, and median
  excess fall. Grouped by circuit type (long straights vs twisty) only if the grouping is objective (straight
  length from the data).
- Small multiples or one ranked table per race; no chart junk. Caveats printed: public data ~4 Hz, no battery
  channel, team setup and slipstream also change the numbers.
- Engine-maker mapping is a reviewed data file (`slipstream/engines_2026.json`, sources in comments), not
  guessed in code.

## 4. Order of work
1. battery.json in the pipeline + tests + contract (Astra) → Sol tests on all built races.
2. battery.html (Astra, unslop) → Sol tests (no JS errors, every race, sample data, mobile width).
3. season command + season.html (Astra) → Sol tests.
4. Fable (advisor) final check, then owner review. Nothing is deployed.

## Changes after review (Gemini Neon, 2026-12-13) — these override the sections above
1. **Wording:** the page is "Flat-out speed drop", subtitle "where cars lost speed with the accelerator flat
   out — usually the battery running out, but slipstream ending and the rule that cuts electric power above
   290 km/h look the same". Never "where the power ran out" as a fact.
2. **Separate the causes the data can separate:**
   - drop laps with another car within 1.0 s ahead at the line (`energy.gap_ahead_table`; slipstream / overtake);
   - store `peak_speed`; drops that start at >= 300 km/h are shown with a "near top speed — partly the
     290 km/h electric-power cut by rule" note; drops starting lower are the strong cases;
   - ignore the last ~50 m before the braking point (already stopped before `fb` in `clip_feature`; check it).
3. **Season page:** no ranked engine table. Per team: median excess fall and median drop-onset speed on clean-air
   laps, with spread (IQR), grouped under its engine maker and shown per circuit (sorted by longest straight).
   Honda and Audi have one team each — say so on the page.
4. **Add:** a small speed + throttle trace of the selected straight with a 290 km/h line; a per-lap strip
   (one cell per lap) so users see which laps had drops without scrubbing. **Cut:** two-colour overlaid maps
   (use two small maps side by side), circuit-type buckets.
5. **Licence:** OpenF1 data is CC BY-NC-SA 4.0 → generated JSON keeps that licence with attribution
   ("Data: OpenF1, CC BY-NC-SA 4.0") shown on every page; no ads/sponsors; code stays MIT. Add to docs/LEGAL.md.

Engine makers 2026 (Neon, cross-checked with the team list): Mercedes → Mercedes, McLaren, Williams, Alpine;
Ferrari → Ferrari, Haas, Cadillac; Red Bull Ford → Red Bull Racing, Racing Bulls; Honda → Aston Martin;
Audi → Audi.

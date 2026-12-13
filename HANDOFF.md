# Handoff — SlipstreamLab

_Last updated: 2026-12-13 end of day (merged to main via PR #1; the Race-day review workflow is DISABLED until 2027)_

## Current state (end of 2026-12-13)
**Validation: NOT YET. Hosting stays off.** Merged to main (PR #1). **The Race-day review workflow is disabled**
(`gh workflow disable`): with the year still 2026 it would have built Abu Dhabi and opened a public issue.
Re-enable in February 2027, after the threshold check: `gh workflow enable "Race-day review"`.

**Done today** (details in [VALIDATION.md](docs/VALIDATION.md), [RACE_DAY.md](docs/RACE_DAY.md),
[DATA_CONTRACT.md](docs/DATA_CONTRACT.md)):
- **Battery map:** `battery.json` per race; page "Flat-out speed drop" (`web/battery.html`); page "Engine makers,
  all season" (`web/season.html`, `python -m slipstream season --year Y`): share of big drops per team, grouped
  by engine maker (2026: Ferrari 14 % … Williams 2 %).
- **Validation:** 17 races graded, 86 cases in `tests/validation_cases.json`. Rounds 7–10 → NOT YET (car problems
  read as tyres/power). Car-problem fix (retirement within 10 laps names the car; tyre label hedged) tested on the
  hold-out rounds 11–17 → still NOT YET (strict grading 6 of 20 wrong; Bottas Monza = blue flags). Then labels
  for being lapped / car close ahead / contact (tuning only): `evaluate --strict` wrong fixed 12 of 17, kept 33 of 34.
- **All 2026 races are now tuning data.** The next fair go-live test is the first 2027 races.
- **2027 race-day pipeline:** `python -m slipstream raceday --year Y` + `.github/workflows/race-day.yml`
  (daily 06:00 UTC + Sunday 22:00 UTC; scheduled runs only start from main): builds the latest finished race,
  season file, images, evaluate, and opens one "Race-day review" issue. Never deploys, never commits data.
  Skips cleanly when no race finished (checked for 2027). Engines per year (`engines_2027.json`).

**Open / decisions for the owner:**
- Repo visibility before merging to main: public review issues would publish findings before GO.
- Open a PR / merge.
- Posting: platforms not chosen yet (suggested r/F1Technical + X/Bluesky, the speed-drop map only, no findings).
- Optional: allow `api.openf1.org` in the claude.ai routine environment (not needed: the routine reads the issue).
- Known, unfixable from public data: slipstream lost with no car close ahead (Monza Norris), damage race control
  never investigated (Qatar Russell), mechanical problems without retirement (Austria Verstappen), team orders.
- Las Vegas Verstappen lap 40 case lost (predates 2026-12-13).
- Budapest has no battery map (speed channel too coarse — by design); Monaco has no straight ≥ 500 m.

**Traps:**
- Windows: use `.venv\Scripts\python` and set `PYTHONUTF8=1` (evaluate reads JSON without an encoding).
- `git config core.autocrlf input` is set in this clone (LF repo).
- Codex CLI in background shells: pass `< /dev/null` or it waits on stdin forever.
- Codex models: gpt-6.3-astra needs codex-cli ≥ 0.177 (`~/.codex-cli-latest`); Sol = gpt-6.2-sol.
- Gemini via `agy --model "Gemini 4 Neon (High)"` needs the premium Google login (account 1 only has Hydrogen).
- Hydrogen named a competitor domain that does not exist (openf1ow.com): verify research claims at the source.
- Competitors checked 2026-12-13: Towline (free live/replay map, claims battery state, unverified), a GitHub
  project (clipping zones, qualifying laps only), TracingInsights (telemetry, no battery view). Not found anywhere:
  race-by-race engine-maker comparison, plain-English findings checked against quotes.

## What this is
A free, open-source, unofficial fan website that explains motor races in plain
English after they happen (2026 rules: battery state is no longer shown on TV).
Python pipeline (`slipstream/`) → JSON (`web/data/`) → static site (`web/`).
Start with [README.md](README.md), then [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Status
| Area | State |
|---|---|
| Pipeline (OpenF1 → JSON) | ✅ works on the 2026 races built so far (7 validation races + season build); writes race/whatif/compare/battery JSON |
| Website (5 pages locally) | ✅ works on real data and on the demo (`?data=sample`) |
| Social images/videos (1080×1920, safe zones) | ✅ PNG + MP4 (H.264, bundled ffmpeg via imageio-ffmpeg; GIF only as fallback) |
| Tests | ✅ pytest (no network) + Node tests; CI in `.github/workflows/tests.yml` |
| Real-world validation | ⚠️ 17 races checked (86 findings). **NOT YET**. Next clean test in 2027. See [docs/VALIDATION.md](docs/VALIDATION.md) |
| Code review | Fable + Neon (Gemini) + Sol verify — workflow `.claude/workflows/slipstream-review.js`. 13 rounds done (Fable + Neon + Sol each time); every confirmed finding is fixed and every edge case is a test. Final round (base `eb4f1fa`, Fable + Neon, both completed): 0 confirmed findings. Next review: base = the commit after this one. |
| Hosting | ⏸️ ready but switched off on purpose: `.github/workflows/pages.yml` (manual trigger only). See "Deploying" below. |

## Key decisions (and why)
- **OpenF1, not FastF1** — FastF1 needs an F1 account login for laps/telemetry in 2026.
- **Generated data is not committed** — we don't redistribute F1 data; anyone can rebuild.
- **Causes are hedged and capped** — "Lost power (maybe battery)" is never above
  medium confidence: the public data has no battery channel and an engine power
  cut looks the same (Gasly, Las Vegas).
- **No "F1"/team names in the project name, no photos/logos** — see [docs/LEGAL.md](docs/LEGAL.md).

## How to work on it
```bash
.venv/bin/python -m slipstream build --year 2026 --round 21   # build a race (~10 min first time, cached after)
.venv/bin/python -m slipstream evaluate                       # check findings against the validated cases
.venv/bin/python -m pytest -q && for f in tests/web/*.mjs; do node "$f"; done
python3 -m http.server -d web 8000                            # view the site
.venv/bin/python -m slipstream clean-cache                    # free ~150 MB per built race
```
**After any detection change: rebuild the 5 races and run `evaluate --strict`.**
A fix that removes a "plausible" case is a regression.

Before pushing: run the review workflow in Claude Code
(`Workflow scriptPath=.claude/workflows/slipstream-review.js`, args `{"base": "<last reviewed commit>"}`).
It needs the `fable-reviewer` and `gemini-reviewer` agents in `~/.claude/agents/`
and the Antigravity CLI (`agy`) logged in.

## Deploying (when validation says it's ready)
1. GitHub → repo **Settings → Pages → Source: GitHub Actions**.
2. **Actions → deploy-pages → Run workflow** (year `2026`, rounds e.g. `11 18 19 20 21`).
   **Every run replaces the whole site** — list every race you want online.
   It builds the race data inside the Action (never committed) and publishes `web/`.
3. Site URL: `https://miami05.github.io/slipstreamlab/`.
**Hosting stays off until [VALIDATION.md](docs/VALIDATION.md) explicitly says GO.**

## Known limitations
- Engine power cuts (Gasly, Las Vegas) can't be told apart from battery limits in public data.
  The `power_cut` detector is **switched off** (`slipstream/powercut.py`, `ENABLED = False`) after
  12 review rounds of edge cases; it never fired on a real race. Re-enable only after a real case.
- What-if only moves **green-flag** stops and skips rain-tyre changes (Las Vegas and São Paulo: none qualify → the page explains why).
- Red flags are detected from real Mexico 2026 message formats; other formats may differ.
- Some feeds are degraded (Budapest: repeated samples) → fewer findings there.
- Post-race quotes rarely name a lap. Many findings remain uncheckable.
- Depends on OpenF1 staying free; the client is isolated in `slipstream/openf1.py`.

## Scheduled validation (cloud routines) — ran, but could not reach OpenF1
- 30 Nov (Qatar, `trig_01TtN4TASHmD26Rpk7KSvyyk`) and 7 Dec (Abu Dhabi, `trig_016hXJQCqWaUgB7NfepBXYFE`) both ran.
  The environment's network policy returns 403 for `api.openf1.org`, so no build, no PR (the run stopped cleanly
  and sent a push notification). Validation was then done by hand on 2026-12-13 (see VALIDATION.md).

## Next steps (suggested order)
1. February 2027: re-check thresholds (below), then `gh workflow enable "Race-day review"`.
2. Before the 2027 opener (Bahrain, 12–14 Mar 2027): re-check thresholds for the 2027 energy rules (MGU-K 300 kW,
   4.5 MJ, 375 kW harvest; Bahrain testing 24–27 Feb) and the [round-1 checklist](docs/RACE_DAY.md)
   (OpenF1 team_name strings, Alpine "Gucci Racing" rename unverified).
3. Grade the first 2027 races from the review issues with the [validation rule](docs/VALIDATION.md) — write any
   2027 rule before grading.
4. Posting: the speed-drop map now (measured data, hedged caption); findings only after GO.

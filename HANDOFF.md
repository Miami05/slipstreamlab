# Handoff — SlipstreamLab

_Last updated: 2026-12-13 02:00 CET (branch `validation/qatar-abu-dhabi-2026`, HEAD `e8bd15a`, race-day work local)_

## Current state (2026-12-13)
**2027 race-day pipeline, local and uncommitted.** Start with [RACE_DAY.md](docs/RACE_DAY.md)
and [VALIDATION.md](docs/VALIDATION.md). **NOT YET. Hosting stays off.** No deployment,
commit or live issue creation. Pages is unchanged and manual-only.

- `python -m slipstream raceday --year 2027` prepares the latest eligible Grand Prix.
  The new Action handles the cache, artifacts and one review issue per race. The
  claude.ai routine only reads the issue, researches quotes and grades findings.
- Verified locally with `PYTHONUTF8=1`, 214 pytest tests and 42 Node checks. YAML and
  stubbed Git Bash workflow checks passed. The Action has not run on GitHub.
  Cached 2026 skip → `--force` → skip worked offline. Verified four findings in
  `out/raceday/2026-23-yas-marina/summary.md`, three PNGs and a 21-race season.
- Concurrent detector, evaluator, story and accuracy-test edits and rebuilds changed
  the evaluation totals during testing. The race-day change in `build.py` only pins
  the selected session. Recheck `git status --short` and the generated data before
  interpreting results. At round 1 verify the engine map and Alpine names, re-check
  thresholds, and keep tuning races separate from clean validation.

**Step 3, committed in `e8bd15a`.** The season CLI generates `web/data/season-2026.json` from local battery files for 21 races, 11 teams and 5 makers. The chart plots the share of qualifying passes with an excess drop of at least 6 km/h. The season share pools passes, and the secondary spread uses race medians. Race links, browser history and keyboard selection work on the season page. The demo and data contract include the new fields.

- Verified 2026-12-13 with `PYTHONUTF8=1` and `.venv/Scripts/python -m slipstream season --year 2026`. Full pytest passed 191 tests, and all three Node files passed 40 tests.
- Headless Edge against `127.0.0.1:8765` passed 26 checks with zero JavaScript errors, including the season, Shanghai, Spielberg, Baku and the demo at 320 and 1280 px. All five pages fit at 320 px. The specified 9000 ms virtual-time command passed 10 render checks. Local screenshots are `out/season-big-drops-{320,1280}.png`.
- Separate edits appeared in `slipstream/evaluate.py`, `tests/test_accuracy_fixes.py` and `tests/validation_cases.json` during verification. The full pytest rerun on that working tree also passed all 191 tests.
- Resume with `git status --short`, this section, and the season section of `docs/DATA_CONTRACT.md`. The user requested local verification with no commit and excluded the race-build command and changes to `build.py`, `story.py`, `evaluate.py` and `battery.py`.

**Step 2, local working tree.** `web/battery.html` and `web/assets/battery.js` add Flat-out speed drop,
with shared map drawing, navigation, race filtering and demo data. The home page only accepts race links.
All 34 Node tests (including `tests/web/test_battery.mjs`) and 183 pytest tests passed. Chromium checked
the demo and the four local battery races then available (Spielberg, Silverstone, Spa, Yas Marina),
including comparisons at 320px, missing laps and keyboard selection. No pipeline changes, commit or deployment.
Resume by checking `git status --short` and the available battery files.

**Previously committed on this branch:**
- ~~Validate Qatar + Abu Dhabi~~ → **NOT YET** (go-live rule written *before* grading, in docs/VALIDATION.md):
  1 wrong (Russell Qatar, high-confidence tyre wear that was floor damage; disputed by Astra), only 3 of 9
  checkable (rule needs 5), first ✅ confirmed (Norris Abu Dhabi tyres). Codex Astra graded blind, agreed 7/9.
- ~~Why the cloud routines did nothing~~ → both ran (30 Nov, 7 Dec) but the routine environment's network
  policy blocks `api.openf1.org` (proxy 403). Fix = allow that host on claude.ai, or the 2027 plan below.
- ~~Tyre wear capped at medium~~ (like battery): lap times can't tell worn tyres from damage.
- ~~evaluate~~: "confirmed" must stay present like "plausible"; `damage` cause added.
  `evaluate --strict` on all 7 validation races: 5/7 wrong fixed (Gasly LV, Russell Qatar have no fix),
  10/11 kept. **Open:** Verstappen LV now at lap 35 instead of 40 (outside ±3) — happens without today's
  changes too (older review rounds or re-downloaded data); not fixed.
- ~~UI polish~~ (unslop skill, polish mode; Astra built, Sol tested on 12 races + demo).
- ~~Battery map step 1~~: `battery.json` per race (`slipstream/battery.py`, `engines_2026.json`).
- Plan for the rest: docs/BATTERY_MAP_PLAN.md (reviewed by Gemini Neon; its "Changes after review" win).

**Open:** Fable (advisor) final check, then owner decides push/PR.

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
1. Fable final check of the local season page (see the current state above).
2. Follow the [2027 race-day checklist](docs/RACE_DAY.md) at round 1.
3. Apply the current [validation rule](docs/VALIDATION.md) before considering hosting.
4. First social posts from the strongest findings (r/F1Technical — post the image, not a link) only after GO.

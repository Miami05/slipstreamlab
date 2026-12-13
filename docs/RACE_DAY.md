# Race-day review

**Hosting stays off until [VALIDATION.md](VALIDATION.md) says GO.** The current
verdict is **NOT YET**. The first 2027 races are the next clean test. A successful
build only means the material is ready to grade.

## What runs where

The [GitHub Action](../.github/workflows/race-day.yml) runs at 06:00 UTC every
day and 22:00 UTC on Sundays. For a manual run, choose **Race-day review** in
Actions and enter a four-digit year. A blank input and scheduled runs use the
current UTC year.

GitHub Actions has OpenF1 access. The claude.ai routine got a proxy 403 for
`api.openf1.org`. Give the routine the issue to read. Its job is quote research
and grading only. It needs no OpenF1 downloads, builds or publishing access.

1. The runner restores OpenF1 downloads, completion markers and generated
   `web/data` from the last available race-day cache for that year. Each run
   uses a new key with its run ID. Restoring previous races lets the season
   comparison include them. A cold cache starts with just the latest eligible
   race. Missing validation races are left out of evaluation.
2. The CLI selects the latest non-cancelled `session_name=Race` with a known
   `date_end` more than 45 minutes ago. Sprints never count as rounds. It pins
   that session for the build. With no eligible race, or an already completed
   race, it exits successfully and the job skips the upload and issue steps.
3. A build writes the race JSON files, aggregates the season, renders up to
   three social PNGs without video, and runs non-strict evaluation for information.
   The review includes **every** finding, even those without a PNG. A race with
   no findings still gets a review.
4. The 14-day artifact contains `out/raceday/<slug>/summary.md`,
   `web/data/<slug>/`, `web/data/season-<year>.json` and `out/<slug>/*.png`.
   The job opens **Race-day review: <slug>** with the summary as its body.
   Runs are serialized. An exact matching title on an open or closed issue
   prevents duplicates even after cache eviction. A failed lookup fails the job.

The workflow has read access to contents and write access to issues. It never
commits generated data or deploys. Pages remains manual-only. Treat the issue
and images as review material and check repository visibility before enabling
the schedule.

## Run locally

```sh
python -m pip install -r requirements-dev.txt
python -m slipstream raceday --year 2027
python -m slipstream raceday --year 2027 --force
```

On Windows use `.venv/Scripts/python` and set `$env:PYTHONUTF8='1'` in PowerShell.
Local runs only write files. The Action handles GitHub issues and artifacts.

The command skips when `web/data/<slug>/race.json` exists and the matching
session's `.cache/raceday/<slug>.json` records completion after the finish.
For older standalone builds without a marker it checks the index entry,
session key, index generation time and race file modification time. Starting
a build invalidates the marker until the summary is written. Retry an interrupted
run with the same command.

`--force` bypasses the completion check and keeps the 45-minute wait and
download cache. Use it to pick up provisional results after the cache expires.
The calendar refreshes after six hours. Laps and session results have a one-hour
cache lifetime during the first 48 hours after the race. A failed refresh can
fall back to cached data, so read the build notes.

The season page uses the newest year in the selected data index by default.
An indexed race link selects its season. An explicit `season.html?year=2027`
takes priority and works even without an index.

## Round 1 of 2027

- [ ] Check the actual OpenF1 session end and free access. The live lock lasts
      30 minutes after the session ends. The extra 15 minutes give a buffer.
      Confirm the free limits of 3 requests/second and 30 requests/minute.
      The client spaces uncached requests at least 2.1 seconds apart.
- [ ] Compare every OpenF1 `team_name` against [engines_2027.json](../slipstream/engines_2027.json)
      and the exact Haas alias in `battery.py`. The map carries forward the 2026
      suppliers. Verify the reported **Gucci Racing Alpine** rename, which is
      unconfirmed. Check which Alpine spelling actually appears and verify the
      Mercedes mapping. Leave unmapped teams as `unknown`.
- [ ] Re-check detection thresholds against the new energy rules on the first
      races, including MGU-K 300 kW, 4.5 MJ and 375 kW harvest. Review the
      290 km/h caveat and fading slipstream before inferring battery state.
      Public telemetry has no battery channel. Document the check in a heading
      containing `2027` in [VALIDATION.md](VALIDATION.md). Until then the review
      prints a warning for every season from 2027 onward.
- [ ] Freeze the criteria before grading. Keep races used to tune thresholds
      separate from the clean test. Collect driver and team quotes, verify
      each on its original page, and give the findings and evidence to a blind
      second grader. Record verdicts, sources and disagreements in
      [tests/validation_cases.json](../tests/validation_cases.json). Count
      unknowns separately. Apply the go-live rule in the validation document
      before considering any GO.

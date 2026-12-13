# Validation: are our explanations right?

**Status (2026-12-13): 17 races checked (86 findings). Car-problem fix tested on a hold-out (rounds 11–17): still NOT YET — blue-flag laps, car-ahead caveats, slipstream. Next clean test: the first 2027 races. Don't share findings widely yet.**

## The big weakness

We don't know yet whether the explanations are right. "Battery ran low" is an
educated guess from speed and throttle, recorded only about 4 times per
second. There is no battery data to check it against. If the tool says
"battery" and the team later says "engine problem", people lose trust fast.

## The fix: compare with what was said after the race

After every race we build, compare each finding with what drivers and teams
said afterwards (driver interviews, team race reports, reputable motorsport
press). Record the result in the table below.

| Verdict | Meaning |
|---|---|
| ✅ Confirmed | A driver/team/press source names the same cause on the same part of the race |
| 🟡 Plausible | Nothing contradicts it, and the context fits (e.g. "we were struggling with energy") |
| ❌ Wrong | A source gives a different cause (engine problem, damage, traffic, lifting for a yellow flag…) |
| ⬜ Unknown | Nobody talked about it |

**Goal:** over 3–4 races, most checkable findings are ✅/🟡 and very few ❌.
Every ❌ becomes a test case and a detection fix. If ❌ is common, lower the
confidence levels or stop showing that kind of finding.

## Go-live rule (written 2026-12-13, before Qatar/Abu Dhabi were graded)

Qatar (round 22) and Abu Dhabi (round 23) are the out-of-sample test: the accuracy
fixes were tuned on the four races below, so only new races show whether they hold.
No detection changes until both races are graded.

**GO LIVE** only if all of these hold across both races together:

1. At most **1 wrong** cause.
2. **No wrong** cause at **high** confidence.
3. No wrong cause in a pattern that is already "fixed" (rain, traffic / blue flags,
   cooling) — that would mean the fix failed on new data.
4. At least **5 checkable** findings (✅/🟡/❌). "Unknown" never counts as a pass;
   fewer than 5 checkable = **NOT YET** (too little evidence), not GO.

Every verdict needs a source URL and a quote checked on that page. A second model
(Codex Astra) grades the same findings and quotes without seeing our verdicts;
disagreements are listed.

### Extension (written 2026-12-13, before rounds 7–10 were graded)

Qatar + Abu Dhabi gave too little evidence (3 checkable). The same test is extended to four more races that
were never used for tuning: Barcelona (7), Austria (8), Silverstone (9), Spa (10), all after the Miami rule change
(same energy rules as rounds 18–23). Graded with the current code, no detection changes until all four are done.

**GO LIVE** only if, across all six out-of-sample races (7, 8, 9, 10, 22, 23) together:
1. wrong causes are at most **10 %** of checkable findings,
2. **no** wrong cause at high confidence among findings made with the current code (tyre wear is now capped at
   medium; the Qatar Russell case was made before the cap and stays counted in rule 1),
3. no wrong cause in an already fixed pattern (rain, traffic / blue flags, cooling),
4. at least **12 checkable** findings. Fewer = NOT YET.
Research: post-race quotes collected by Gemini Neon, every quote used for a verdict re-checked on its page;
Codex Astra grades blind; disagreements listed.

## Results

### 2026 Las Vegas Grand Prix (round 21)

Checked 2026-11-22 against post-race statements (Formula1.com "What the teams said",
Wolff interview, PlanetF1, The Race/Pitpass via Gemini Hydrogen research).

| Finding | Our confidence | Verdict | Source / note |
|---|---|---|---|
| Russell, lap 37, full throttle but −49 km/h → battery | high | 🟡 Plausible | Russell: his energy mode "left me very vulnerable in the middle sector". No lap-specific statement. ([PlanetF1](https://www.planetf1.com/news/george-russell-f1-2026-las-vegas-grand-prix-crash)) |
| Verstappen, lap 40, full throttle but −41 km/h → battery | high | 🟡 Plausible | Red Bull: "The whole race was about managing the deployment, timing everything correctly." ([F1.com teams](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-las-vegas-2026.2UjFcltnN1WABnZawPqeyP)). Verstappen: "just trying to press the battery whenever it was correct or defend" (pitdebrief.com, via Hydrogen) — deliberate energy management, not a failure. |
| Bortoleto, lap 14, lifted 3 s early → saving energy | medium | ⬜ Unknown | Only "issues on my car throughout the weekend". |
| Gasly, lap 6, full throttle but −27 km/h → battery | medium | ❌ **Wrong cause** | Gasly: "we had to turn the power down throughout the race to manage our engine temperatures" (≈45 of 50 laps). The power loss was real; the cause was engine heat, not the battery. ([F1.com teams](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-las-vegas-2026.2UjFcltnN1WABnZawPqeyP)) |

**Lesson from Las Vegas:** the detector finds *real power losses*, but "battery"
is only one possible cause. Engine-temperature power reduction looks the same
in speed/throttle data. Changes made:
- Wording: "lost power — possibly the battery" instead of "battery ran low".
- Battery causes are capped at medium confidence.
- A "probably a car problem" detector (`power_cut`) was built and then **switched off**
  (2026-11-23, `slipstream/powercut.py`, `ENABLED = False`): it never fired on a real race, review
  rounds kept finding cases where scattered laps could produce a false claim, and Gasly's power cut
  is not visible in the public data (his top speed was normal). **Gasly Las Vegas stays a known
  wrong cause** — `evaluate` reports it as FAIL (5 of 6 wrong cases fixed). Turn the detector back
  on only after a real race shows a clear, confirmed case and the rule is re-checked on it.

### 2026 United States GP (round 18) — checked 2026-11-22

| Finding | Conf. | Verdict | Source / note |
|---|---|---|---|
| Perez lap 28 → saving energy | high | ❌ Wrong | Being lapped: "we basically went straight into the blue flags" (pitdebrief.com) |
| Albon from lap 28 → tyres | high | 🟡 Plausible | "I've got no rears!" — but he also had damage (alexalbon.com) |
| Russell from lap 32 → tyres | high | ❌ Wrong | Traffic: "I caught up to Oscar, and I just couldn't overtake" (gpblog.com) |
| Alonso lap 55 → saving energy | medium | ⬜ Unknown | Only lap-1 floor damage mentioned |
| Antonelli from lap 11 → tyres | medium | 🟡 Plausible | Pirelli: first-stint degradation as predicted |

### 2026 Mexico City GP (round 19)

| Finding | Conf. | Verdict | Source / note |
|---|---|---|---|
| Hülkenberg lap 67 → saving energy | medium | ❌ Wrong cause | "We struggled with temperatures throughout" — lifting to cool, not to save energy (pitpass.com) |
| Leclerc lap 40 → saving energy | medium | 🟡 Plausible | Ferrari managing; no lap-specific quote |
| Colapinto from lap 19 → tyres | medium | 🟡 Plausible (weak) | Fits pit timing; Pirelli: degradation "within expected levels" |
| Leclerc from lap 11 → tyres | medium | 🟡 Plausible (weak) | same |
| Hamilton from lap 35 → tyres | medium | 🟡 Plausible (weak) | same |

### 2026 São Paulo GP (round 20)

| Finding | Conf. | Verdict | Source / note |
|---|---|---|---|
| Gasly from lap 44 → tyres | high | ❌ Wrong | Rain returned; fresh softs fitted lap 37 (pitdebrief.com) |
| Albon from lap 52 → tyres | medium | ❌ Wrong | Rain; fresh softs fitted lap 43 (f1network.net, williamsf1.com) |
| Norris lap 55 → lost power (maybe battery) | medium | ⬜ Unknown | No statement about power |
| Bortoleto lap 30 → lost power (maybe battery) | medium | 🟡 Plausible (strong) | "I got stuck… we are limited by 250 kW in the straight" (pitdebrief.com) |
| Hadjar lap 46 → lost power (maybe battery) | medium | ⬜ Unknown | No statement about power |

### 2026 Qatar GP (round 22) — checked 2026-12-13 (out of sample)

Built with the current code; no detection changes before grading. Sources:
[F1.com "What the teams said"](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-qatar-2026.g6YbgxKkDW7Udph8h1Yti),
[grandprix.com Sunday quotes](https://www.grandprix.com/races/qatar-gp-2026-sunday-team-quotes.html),
[Autosport report](https://www.autosport.com/f1/news/f1-qatar-gp-report/10879111/),
[Autosport on Russell](https://www.autosport.com/f1/news/russell-cant-catch-a-break-in-qatar-lindblads-broken-endplate-was-the-culprit/10879228/).

| Finding | Conf. | Verdict | Source / note |
|---|---|---|---|
| Perez lap 10 → tyres | high | ⬜ Unknown | Nothing on his first stint; Cadillac: "we managed tire degradation reasonably well" |
| Russell lap 41 → tyres | high | ❌ **Wrong** (disputed) | Floor damage from debris on lap 1–2: "We lost a significant amount of downforce and performance" (Russell); Wolff: "three quarters of a second down". Astra graded this 🟡: Autosport says the damage "caused his tyres to degrade more". We count it as wrong: the cause was damage, not tyre wear. |
| Norris lap 45 → tyres | medium | 🟡 Plausible (strong) | "the Medium tyre had lost performance" in the final stint. McLaren also mentions kerb damage (no lap). Astra graded ✅. |
| Norris lap 49 → lost power (maybe battery) | medium | ⬜ Unknown | No statement about power |

**Missed:** Alonso retired on lap 34 with a battery failure ("we had a battery issue on Fernando's car on Lap 34", Honda). The tool reported nothing for him — a car that stops is not a "slowed down" moment.

### 2026 Abu Dhabi GP (round 23) — checked 2026-12-13 (out of sample)

Sources: [F1.com "What the teams said"](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-abu-dhabi-2026.5eoImw0Keg2swcK80RduQ8),
[GrandPrix247 team reports](https://www.grandprix247.com/grand-prix-f1-weekend-news/abu-dhabi-grand-prix-teams-and-drivers-report-from-yas-marina-circuit).

| Finding | Conf. | Verdict | Source / note |
|---|---|---|---|
| Leclerc lap 54 → lost power (maybe battery) | medium | ⬜ Unknown | No statement about power; he had front-wing damage (no lap) |
| Norris lap 42 → tyres | medium | ✅ **Confirmed** | "The Medium tyres were difficult at the end, particularly because we had stopped earlier and were on older tyres." Stella and Piastri say the same — the first confirmed finding. |
| Gasly lap 26 → tyres | medium | ⬜ Unknown | One-stop race; only "we had enough pace and enough margin" |
| Leclerc lap 30 → tyres | medium | ⬜ Unknown | Vasseur: "both drivers' pace improved during the second stint" — leans against, but no clear other cause |
| Alonso lap 50 → lost power (maybe battery) | medium | ⬜ Unknown | Krack: "Fernando had a trouble-free race"; the finding itself notes a car close ahead |

**Second grader:** Codex Astra (gpt-6.3-astra) graded the same 9 findings from the same quotes without seeing our
verdicts. It agreed on 7 of 9; the two disagreements (Russell, Norris Qatar) are noted above.

### Go-live check (rule above)

| Rule | Result |
|---|---|
| 1. At most 1 wrong | ✅ 1 wrong (Russell) — 0 if Astra's grading is used |
| 2. No wrong at high confidence | ❌ Russell was **high** |
| 3. No wrong in an already fixed pattern | ✅ damage is a new pattern |
| 4. At least 5 checkable findings | ❌ only **3** of 9 (Astra: 3 as well) |

**Verdict: NOT YET.** Not because many causes were wrong — only one was, and it is disputed — but because
two races gave too little evidence: 6 of 9 findings nobody talked about. The tool's weakest claim is still
tyre wear at high confidence; a high-confidence tyre finding that is really damage is exactly what costs trust.

### Rounds 7–10 (Barcelona, Austria, Silverstone, Spa) — checked 2026-12-13 (out of sample)

24 findings. Quotes collected by Gemini Neon; every quote used for a verdict was re-checked on its page
(10 of 11 found; Hamilton's was reworded on the page, same meaning; the Guardian live blog could not be fetched,
so its lap-27 quote is not used). Codex Astra graded blind and agreed on 20 of 24. Full list with notes:
`tests/validation_cases.json`.

| Race | Finding | Conf. | Verdict | Decisive quote |
|---|---|---|---|---|
| Barcelona | Bottas lap 7 → tyres | low | ❌ Wrong (car problem) | "We saw an issue with some overheating issue again" — retired after 15 laps |
| Barcelona | Leclerc lap 49 → tyres | low | ⬜ Unknown (Astra 🟡) | two-stop "a bit of a mistake", but a hydraulic failure ended his race |
| Austria | Hamilton lap 40 → lost power | medium | 🟡 Plausible (strong) | "It's just deployment at the end. Ours tails off" |
| Austria | Leclerc lap 69 → lost power | medium | 🟡 Plausible | teammate on Ferrari deployment tailing off |
| Austria | Lindblad lap 33 → tyres | medium | ❌ Wrong, disputed (team order) | struggled with braking and on the Hard; radio "Lift off, please" to hold position (Claude 🟡 weak, Astra ❌ brakes) |
| Austria | Ocon lap 45 → tyres | medium | 🟡 Plausible | "I'm sliding on the tyres… after that, I'm getting overtaken" |
| Austria | Verstappen lap 34 → tyres | medium | ❌ Wrong (car problem) | "for half the race, problems with the rear of the car", brake issues |
| Silverstone | Alonso lap 33 → lifted off | medium | 🟡 Plausible (weak) | Honda: "challenging for energy management" |
| Silverstone | Piastri lap 9 → tyres | medium | 🟡 Plausible (weak) | Pirelli: degradation higher in the opening phase |
| Silverstone | Hülkenberg lap 30 → lost power | medium | ❌ Wrong, disputed (car problem) | gearbox issue, "turning point… round Lap 34" (Astra ⬜: started later) |
| Spa | Ocon lap 33 → lost power | medium | 🟡 Plausible | "still struggling with straight-line speed" |
| Spa | Piastri lap 29 → tyres | medium | 🟡 Plausible (Astra ✅) | Stella: damage "accelerated degradation in the second half of both stints" |
| Spa | Colapinto lap 36 → lost power | medium | 🟡 Plausible (strong) | "you lose 7 tenths just with the tow and the energy" |
| Spa | Verstappen lap 28 → tyres | medium | 🟡 Plausible | "we struggled a bit on the Hard tyres in terms of grip" |

The other 10 findings: nobody talked about them (⬜).

### Go-live check, extended rule (six out-of-sample races: 7, 8, 9, 10, 22, 23)

| Rule | Result |
|---|---|
| 1. Wrong ≤ 10 % of checkable | ❌ **5 of 16 = 31 %** (Astra's grading: 3 of 16 = 19 %) |
| 2. No wrong at high confidence (current code) | ✅ none (all wrong findings are medium or low) |
| 3. No wrong in an already fixed pattern | ✅ none |
| 4. At least 12 checkable | ✅ 16 |

**Verdict: NOT YET — and now for a clear reason.** The evidence is enough; the error rate is too high.
**New error pattern: car problems read as tyre wear or lost power** — overheating (Bottas), a mechanical rear/brake
problem (Verstappen, Austria), a gearbox failure (Hülkenberg), floor damage (Russell, Qatar). Lap times and speed
traces alone cannot tell these apart. Next fix to try: say so in the label (e.g. "Got slower over the stint —
worn tyres or a car problem") and/or detect a car problem from what follows (retirement, unplanned stop,
car-problem race-control messages), then re-check the 52 cases with `evaluate --strict`.

### Rule for the car-problem fix (written 2026-12-13, before any code change)

Rounds 7–10, 18–23 are now **tuning data**: re-checking their 52 cases after the fix only shows regressions,
never go-live evidence.

**Hold-out for go-live:** rounds **11–17** (all after the Miami rule change; the 2026 season has 23 races in OpenF1, so there is no round 24). While checking the retirement signal, the kind and lap of three hold-out findings were seen (Zandvoort Bottas, Baku Alonso, Kuala Lumpur Albon), but no quotes and no verdicts. Their findings are not read
until the fix is frozen and committed; then they are graded the same way (Neon quotes, re-checked at the source,
Astra blind). Rounds 1–6 stay unused (1–3 are before the Miami change).

**The fix:** (a) a driver who retires within 10 laps after a finding gets the label "… then retired on lap N
(probably a car problem)"; (b) the tyre label becomes a hedge: "Slower over the stint (worn tyres or a car
issue)". Race-control messages were checked and never name mechanical trouble, so they are not used.

**Grading of the hedge, fixed in advance:** a hedged tyre finding whose real cause was a car problem is
**not counted as right and not as wrong**: it leaves the checkable count and is listed separately as a
"hedge hit". If hedge hits are more than a third of the checkable tyre findings, tyre findings are reported as
not useful. The evaluator only counts a wrong case as fixed when the specific retirement signal names it
(`CAUSE_WORDS` matches "probably a car problem", never the hedge wording).

**GO LIVE** on the hold-out only if: wrong ≤ 10 % of checkable, at least 12 checkable, no wrong at high
confidence, no wrong in an already fixed pattern.

### Hold-out rounds 11–17 after the car-problem fix — checked 2026-12-13

34 findings (the code frozen at `5e21c67`). Quotes collected by Gemini Neon; every quote behind a verdict
re-checked on its page (18 of 19 found; the Williams Singapore radio page failed, so Albon's "level 4 LiCo"
is not used). Astra graded blind. **The two gradings split one way:** Astra called 6 findings wrong that Claude
called unknown. Claude built the fix, so the stricter grading is kept wherever they disagree, following the
earlier precedents (Austin Russell "stuck behind" = wrong; Austin Pérez blue flags = wrong).

| Finding | Conf. | Verdict | Decisive quote |
|---|---|---|---|
| Monza Bottas lap 48 → lost power | medium | ❌ Wrong (blue flags, **already-fixed pattern**) | "my last stint was pretty mixed with the blue flags"; lap 48 is on his blue-flag list |
| Zandvoort Hamilton lap 66 → tyres | low | ❌ Wrong, disputed (traffic) | "could not find a way past Russell" — the finding itself said "may be traffic" |
| Madrid Antonelli lap 18 → lifted off | low | ❌ Wrong, disputed (traffic) | Verstappen: "Kimi was getting held up by Charles" — the finding itself named the car ahead |
| Baku Bearman lap 48 → lost power | medium | ❌ Wrong, disputed (traffic) | "after the restart I was really stuck there" — the finding itself named the car ahead |
| Monza Norris lap 23 → lost power | medium | ❌ Wrong, disputed (slipstream) | "losing the tow … in the middle phase of the race" |
| Baku Lawson lap 47 → lifted off | low | ❌ Wrong, disputed (damage) | "it put a hole in my floor, and we just couldn't fight after that" |
| Baku Alonso lap 17 → **retired, probably a car problem** | low | ✅ Confirmed | "losing a lot of time on the straights", suspected PU issue, retired lap 20 |
| Bahrain/Sepang Albon lap 36 → **retired, probably a car problem** | low | ✅ Confirmed | "a gearbox problem that ended our race" |
| Singapore Hamilton lap 32 → tyres | medium | ✅ Confirmed | "I was struggling massively with tyre degradation" |
| Zandvoort Bottas lap 41, Singapore Lindblad lap 34 → tyres | medium | 🔸 Hedge hit (car problem) | hydraulic rear-wing issue; "power unit consistency issues" |

Plus 11 plausible findings (Bortoleto, Hadjar, Ocon, Russell ×2, Bearman, Pérez, Lindblad ×3, Albon) and 18 unknown.
Full list: `tests/validation_cases.json`.

**Go-live check on the hold-out:**

| Rule | Strict grading (kept) | Lenient (own "may be traffic" caveat excuses the label) |
|---|---|---|
| 1. Wrong ≤ 10 % of checkable | ❌ 6 of 20 = 30 % | ❌ 3 of 17 = 18 % |
| 2. No wrong at high confidence | ✅ | ✅ |
| 3. No wrong in an already fixed pattern | ❌ Bottas (blue flags), and traffic ×3 | ❌ Bottas (blue flags) |
| 4. At least 12 checkable | ✅ 20 | ✅ 17 |
| Hedge hits ≤ 1/3 of checkable tyre findings | ✅ 2 of 11 | ✅ |

**Verdict: NOT YET.** What worked: the retirement signal was right both times it fired (Alonso, Albon), and the
tyre hedge caught two car problems honestly. What is left: (1) speed drops on blue-flag laps (the detector keeps
them by design — Bottas shows that is wrong at least sometimes); (2) findings whose own text says a car close
ahead "can explain it" still lead with a cause; (3) slipstream/tow and damage.

**Rounds 11–17 are now tuning data too.** The only unread rounds under the current rules are 4–6 (about 10
findings: fewer than the 12 checkable needed), and rounds 1–3 ran under the earlier energy rules. So **the next
clean test is the first 2027 races** (new energy rules: thresholds must be re-checked first). Hosting stays off.

### Fixes after the hold-out (2026-12-13) — tuning only, not go-live evidence

All graded rounds are tuning data now; these numbers only show that nothing regressed.
- **Being lapped:** a speed drop on a blue-flag lap is labelled "Lost speed while being lapped (maybe moving
  aside, maybe battery)" (Monza Bottas). Deleting those findings was tried and rejected: it also removed São
  Paulo Bortoleto, whose own quote supports the battery.
- **A car close ahead:** when the finding's own text says so, the label leads with it ("probably slipstream or
  traffic, maybe battery" / "probably traffic, maybe saving energy / worn tyres").
- **Contact:** a two-car incident in race control before the finding (a collision, or no other offence named)
  gives "… after contact on lap N (maybe damage …)" (Spa Piastri, Baku Lawson). Incidents for track limits,
  driving erratically etc. are ignored (Zandvoort Hamilton).
- Not fixable from public data: losing a slipstream with no car close ahead (Monza Norris), damage that race
  control never investigated (Qatar Russell), mechanical problems without a retirement (Austria Verstappen),
  team orders (Austria Lindblad).

`evaluate --strict` on all 86 cases: wrong fixed **12 of 17** (was 7), plausible/confirmed kept **33 of 34**
(Las Vegas Verstappen was lost before today). A variant label that still names the original cause as one
option counts as the same finding.

## Summary after 4 races (19 findings, before the fixes)

| ✅ Confirmed | 🟡 Plausible | ⬜ Unknown | ❌ Wrong |
|---|---|---|---|
| 0 | 9 | 4 | **6** (40 % of checkable findings) |

**Verdict: not ready to share widely.** The errors fall into four fixable patterns:

| Pattern | Cases | Fix |
|---|---|---|
| Rain read as tyre wear | Gasly, Albon (Brazil) | Use OpenF1 `weather` rainfall; exclude wet laps |
| Traffic read as tyres/energy | Russell (USA), Perez (USA, blue flags) | Gap to car ahead (`intervals`), blue-flag messages |
| Cooling read as energy saving | Hülkenberg (Mexico) | Label "Lifted off early (saving energy or cooling the car)" |
| Engine power cut read as battery | Gasly (Las Vegas) | **Not fixed.** Detector built, then switched off (not visible in public data; see above) |

By type: "Lost power (maybe battery)" was the most reliable (1 wrong of 7);
tyre wear the least (3 wrong of 9). These 19 cases are stored in
`tests/validation_cases.json` so every change is checked against them.

**Note on AI research:** Gemini Hydrogen labelled Russell "CONFIRMED" although its
quote never mentions the battery. Always check the verdict label against the
quote itself; the table above uses our own verdicts.

## Smaller weaknesses (known)

- **What-if is still rough.** In Las Vegas it only works for 1 driver, because
  almost everyone stopped under the safety car and the what-if only moves
  green-flag stops. Tyre wear there came out flat, so gains are 0 with wide ranges.
- **Depends on OpenF1.** FastF1 already needs an F1 account login in 2026; OpenF1
  could follow. The client is isolated in `slipstream/openf1.py` so a different
  source can be swapped in.
- **Some races have poor data.** Budapest 2026 has heavily repeated speed and
  position samples, so the pipeline skips battery/energy and compare there rather
  than invent findings. Expect fewer stories for such races.
- **Niche audience.** The audience is fans who care about the "why". That is a
  niche — but the right one for content.

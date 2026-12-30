# AI workflow showcase — how VANTAGE was built

*Entry for the optional **Best AI-Powered Workflow Story** bonus prize — Cloud9 × JetBrains: Sky's The Limit Hackathon 2026, Category 1 (VAL/GC).*

**Repo (MIT):** https://github.com/wlsdnn1212-eng/vantage-scout · **Live demo:** https://htmlpreview.github.io/?https://raw.githubusercontent.com/wlsdnn1212-eng/vantage-scout/main/single.html · **Demo video (2:42):** https://youtu.be/1spBdTDviFQ

## In one paragraph

VANTAGE was built end-to-end by an AI coding agent in one working session on 25 December 2026: a Python data pipeline run against the full 857-series GRID corpus (1.02 GB of compressed feeds and ability supplements), an aggregate compiler, a single-file vanilla-JS dashboard, a 10-page report, a 10-slide deck and a narrated 2:42 video. The decisive thing the AI workflow gave us was not typing speed — it was the **number of complete build → look → fix loops** we could afford against real data, and the habit of checking every claim against a number instead of a hunch.

## At a glance

| | |
| --- | --- |
| Data processed | 857 GRID series feeds + 856 ability supplements → **1.34M casts · 40,623 valid rounds · 160 teams · 38 events · 13 maps · 111 abilities · 32 patches** |
| Shipped aggregate | 53,498 heat groups · 809,385 grid cells · **130,123 hotspots** · 284,102 kills · 8,191 Operator kills · 15,651 round-start Operator holds |
| Pipeline time (4 vCPU) | extract **220.8 s** · Operator-possession pass 76.7 s · aggregate 30.3 s |
| Payload | 13.47 MB JSON → 3.87 MB gzip-9 → 5.15 MB base64 → **5.93 MB self-contained `single.html`**; load → interactive **922 ms**; tab switch 79–151 ms |
| Verification | 14 unittest cases · Playwright QA (25 checks, 0 console errors, 390 px mobile) · measured benchmark |

## Three moments that show the workflow

### 1. The bug the agent caught — and the check that proved the fix

First render looked plausible: heat on the right maps, hotspots in believable places. But a third of the "setup" casts showed a **median cast time of ~105 s** and hotspots sitting in spawn. The agent stopped polishing the UI and wrote a one-question check: *how many casts land after the round they were assigned to has already ended (round start = freeze time)?* Answer: **21%**.

Root cause: buy-phase placements (barriers, trapwires set before the round starts) were being attached to the **tail of the previous round** instead of the round they set up. The fix attributes each cast to the round whose freeze-time timestamp precedes it, and clamps elapsed time to 0 s. It moved **52,000 casts** and the check dropped from **21% → 0.6%**. Every surface now labels `0 s` as "buy-phase placement" — the app, the report and the deck.

### 2. The change we rejected — and why

We first calibrated the minimap by fitting the transform to the tan "site" clusters drawn on each valorant-api silhouette. It *looked* close, but when we projected 10k+ real cast coordinates onto the silhouette mask, only **50–75%** landed inside the map — heat would have bled onto walls and out-of-bounds. That fit was thrown away. Instead the agent fitted the world-bounds → silhouette bounding box (the silhouettes are rotated 90° against the GRID world frame) and **validated it numerically on the same 10k+ sample**: 11/13 maps now land **95–100%** of casts inside (Bind and Abyss 87%), which is the number shown on the Method tab.

A second idea was rejected outright: inferring where an ability *lands*. GRID records where a player *casts*, not where the utility lands. Rather than invent a landing point, the tool shows the caster's position (cast heat) and the mean aim arrow separately — and says so in the honest limits.

### 3. The instruction that worked: make the evidence visible

The working rule that shaped the most was simple — **every claim carries its sample**. Beside each share: casts, distinct rounds, round coverage, median cast time, and a 95% Wilson interval; groups under 8 casts are flagged "small sample". On screen that turns into a sentence a coach can argue with:

> **G2 Esports · Haven · Defense — Vyse's Razorvine: 54% of casts land in the #1 spot, C Window** (141 casts · 85 rounds · 95% CI 48–60%), median cast time 0 s (buy-phase placement), win rate when cast 62% vs baseline 61% (125 rounds).

Because the dashboard, the report and the deck all read the same `demo/data.json`, that rule applied to all three at once.

![Utility Map — G2 Esports, Haven, Defense, Vyse's Razorvine](qa/shots/01_utility_default.png)
*Utility Map — G2 Esports · Haven · Defense · Vyse's Razorvine: 54% at C Window (141 casts · 85 rounds · 95% CI 48–60%).*

![Operator Profiler](qa/shots/04_operator.png)
*Operator Profiler — Operator kills by angle, round time and map; possession from the freeze-time inventory.*

![Anti-Strat](qa/shots/05_antistrat.png)
*Anti-Strat — the opponent's top placeable setups plus the ban-priority table.*

![Self-Scout](qa/shots/06_selfscout.png)
*Self-Scout — the same engine on Cloud9 / Cloud9 GC, ranked by the most repeated tells.*

![Method](qa/shots/07_method.png)
*Method — definitions, limits and the JetBrains tooling note live in the app itself.*

## The loop, step by step

| stage | what happened |
| --- | --- |
| **Schema discovery** | Read the GRID README/AGENTS notes and probed two series: found `weaponKills` in kill deltas (Operator attribution) and the freeze-time full-state inventory (Operator possession) — two independent signals for the Operator profiler. |
| **Extractor** | Wrote `vantage/extract.py`: substring pre-filter before `json.loads` (≈70% of lines skipped cheaply), 4 workers over 8 shards — 1.34M casts / 284k kills / 40.6k valid rounds in 221 s on 4 vCPU. |
| **Map calibration** | Fitted world-bounds → silhouette bounding box and validated it by casting 10k+ sample coordinates onto the silhouette mask (11/13 maps 95–100% inside, Bind/Abyss 87%). An earlier "fit to site clusters" attempt (50–75%) was thrown away. |
| **The bug the data exposed** | Round attribution via the round-start (freeze-time) timestamp; elapsed clamped to 0 s. Moved 52k casts; "casts after round end" **21% → 0.6%**. |
| **Payload engineering** | 1.34M casts at 10.08 bytes/cast = 13.47 MB aggregate. Hotspots pre-clustered, cells as sparse `[cell,count]` pairs, gzip-9 + base64 embedded in `single.html` and decoded with `DecompressionStream`. |
| **Dashboard** | `demo/app.js` (1,006 lines, no framework): canvas heat layer with offscreen blur, hotspot rings and aim arrows, callout labels, hover tooltip, four views, searchable team picker, self-scout scoring (share × √rounds), Wilson intervals in JS. Typography: Inter + **JetBrains Mono**. |
| **Verification** | 14 unittest cases + a 25-check Playwright QA script (boot, default view, canvas ink, team/side/map switching, search, all five tabs, mobile 390 px overflow, **0 console errors**) + a benchmark with browser timings (`bench/results.json`). |
| **Documents** | Report and deck built with a reportlab toolkit from the *same* `demo/data.json` and `bench/results.json` (no hand-copied numbers); the video reuses deck slides + live screenshots with TTS narration. |

## Where AI helped most — and where it didn't

* **Helped:** exploring an unfamiliar 1 GB dataset fast; writing a streaming extractor with a substring pre-filter; fitting and *validating* map calibration numerically; generating consistent numbers across UI, report, deck and video; and — the big one — turning "the page looks weird" into a testable data hypothesis (buy-phase attribution) instead of a cosmetic tweak.
* **Didn't help:** the decorative judgment calls (palette, layout hierarchy) needed several look-at-the-screenshot loops; the sandbox's 2 GB memory cap blocked a full PyCharm headless inspection (below). And the agent was wrong sometimes — the site-cluster calibration above is one attempt it proposed and we discarded because the validation number said so.

## JetBrains tooling — what was actually used

Plain facts, no invented usage:

* **PyCharm Community 2025.3** (build `PY-253.28294.336`, JBR 21.0.8) — installed and executed headless (`bin/inspect.sh`) against the `vantage/` package with the inspection profile committed at `.idea/inspectionProfiles/Vantage.xml` (the `.idea/` project files come from that setup). PyCharm loaded the profile and began analysing; the build sandbox limits a process's data segment to 2 GB, so the JVM ran out of direct-buffer/heap memory before the JSON report was written. The exact run log is committed at `evidence/jetbrains/pycharm_inspect_run.log` — **no claim that the inspection completed**.
* **JetBrains Mono** (SIL OFL, JetBrains' open-source typeface) — the dashboard's numeric typeface for counts, percentages and intervals, self-hosted as a subset woff2 in `demo/fonts/`.
* **Not used: Junie, JetBrains Air.** We registered and requested the hackathon's free JetBrains trial codes; the organizer's update said the All Products Pack / AI Ultimate codes were out of supply (as of 29 December 2026), so those tools were not available to us. We state this plainly rather than claiming tools we did not run.

## Evidence you can check in this repo

* `tests/test_vantage.py` — 14 unittest cases (`python3 -m unittest discover -s tests`, ~1 s, all pass)
* `qa/selftest.py` + `qa/shots/` — Playwright QA (25 checks, 0 console errors, 8 screenshots incl. 390 px mobile)
* `bench/results.json` — measured pipeline, payload and browser timings
* `evidence/jetbrains/pycharm_inspect_run.log` — the PyCharm headless run, OOM included
* `docs/VANTAGE_Report.pdf` (10 pages) · `docs/VANTAGE_Pitch_Deck.pdf` (10 slides) · `docs/VANTAGE_Demo.mp4` (2:42)
* `single.html` — the submitted, self-contained dashboard (5.9 MB, works offline)

## Reproduce the AI-visible parts

```bash
python3 -m vantage.extract --workers 4       # data pipeline (857 feeds + supplements)
python3 -m vantage.extract_op                # Operator possession pass
python3 -m vantage.aggregate                 # → demo/data.json
python3 demo/build_single.py --links demo/links.json   # → single.html
python3 -m unittest discover -s tests        # 14 tests
CHROME_BIN=... python3 qa/selftest.py        # Playwright QA: 25 checks, 0 console errors
python3 bench/run_benchmark.py --browser     # → bench/results.json
```

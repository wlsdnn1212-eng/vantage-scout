# AI workflow showcase — how VANTAGE was built

*Entry for the optional **Best AI-Powered Workflow Story** bonus prize (Sky's The Limit 2026).*

## In one paragraph

VANTAGE was built end-to-end by an AI coding agent in one working session: a Python data pipeline run against the full
857-series GRID corpus (1.02 GB zstd), an aggregate compiler, a single-file vanilla-JS dashboard, a 10-page report, a
10-slide deck and a narrated 2:42 video. The decisive thing an AI workflow gave us was not typing speed — it was the
**number of complete build → look → fix loops** we could afford against real data, including one bug that only showed up
when the rendered page disagreed with the data.

## What the AI did, step by step

| stage | what happened |
| --- | --- |
| **Schema discovery** | Read the GRID README/AGENTS notes and probed two series: found `weaponKills` in kill deltas (Operator attribution) and the freeze-time full-state inventory (Operator possession) — two independent signals for the Operator profiler. |
| **Extractor** | Wrote `vantage/extract.py`: substring pre-filter before `json.loads` (≈70% of lines skipped cheaply), 8 sharded workers, 1.40M casts / 298k kills / 42.6k rounds in 221 s on 4 vCPU. |
| **Map calibration** | The valorant-api silhouettes are rotated 90° vs the GRID world frame. Rather than eyeballing, the agent fitted the transform from world bounds → silhouette bounding box and **validated it by casting 10k+ sample cast coordinates onto the silhouette mask**: 11/13 maps land 95–100% of casts inside (Bind/Abyss 87%). An earlier "fit to site clusters" attempt produced 50–75% coverage and was thrown away. |
| **The bug the data exposed** | First render: a third of "setup" casts showed median ~105 s and hotspots like "spawn" on the wrong round. Diagnosis: buy-phase placements were being attached to the *previous* round's tail. The fix (round attribution via the round-start / freeze-time timestamp; elapsed clamped to 0 s) moved 52k casts and dropped "casts after round end" from **21% → 0.6%**. The report and the UI now say "0 s = buy-phase placement" everywhere it matters. |
| **Payload engineering** | 1.34M casts at 10 bytes/cast = 13.5 MB aggregate. Clustered hotspots are computed server-side; cells are sparse `[cell,count]` pairs; the whole payload is gzip-9 + base64 embedded in `single.html` and decoded with `DecompressionStream` — load → interactive in **~0.92 s**. |
| **Dashboard** | `demo/app.js` (~1,100 lines, no framework): canvas heat layer with offscreen blur, hotspot rings and aim arrows, callout labels, canvas hover tooltip, four views, searchable team picker, self-scout scoring (share × √rounds), Wilson intervals in JS. Typography: Inter + **JetBrains Mono**. |
| **Verification** | 14 unittest cases + a 9-step Playwright QA script (filters, tabs, hover, mobile 390 px overflow, **0 console errors**) + a benchmark with browser timings. |
| **Documents** | Report and deck built with a reportlab toolkit from the *same* `demo/data.json` and `bench/results.json` (no hand-copied numbers); the video reuses deck slides + live screenshots with a TTS narration. |

## Where AI helped most (and where it didn't)

* **Helped:** exploring an unfamiliar 1 GB dataset fast; writing a 4-worker streaming extractor; fitting and *validating*
  map calibration numerically; generating consistent numbers across UI, report, deck and video; turning "the page looks
  weird" into a testable data hypothesis (buy-phase attribution).
* **Didn't help:** the decorative judgment calls (palette, layout hierarchy) needed several look-at-the-screenshot loops;
  the sandbox's 2 GB memory cap blocked a full PyCharm headless inspection (see below).

## JetBrains tooling — what was actually used

* **PyCharm Community 2025.3** (build `PY-253.28294.336`, JetBrains s.r.o. JBR 21.0.8) was installed and executed
  headless (`bin/inspect.sh`) against `vantage/` with the inspection profile committed at
  `.idea/inspectionProfiles/Vantage.xml`. PyCharm loaded the profile and began analysing; the build sandbox limits a
  process's data segment to 2 GB, so the JVM ran out of direct-buffer/heap memory before the JSON report was written.
  The exact run log is committed at `evidence/jetbrains/pycharm_inspect_run.log` — no claim that the inspection completed.
* **JetBrains Mono** (SIL OFL) is the dashboard's numeric typeface, self-hosted as a subset woff2.
* **Not used:** Junie, JetBrains Air.

## Reproduce the AI-visible parts

```bash
python3 -m vantage.extract --workers 4     # data pipeline
python3 -m vantage.extract_op
python3 -m vantage.aggregate
python3 demo/build_single.py --links demo/links.json
python3 -m unittest discover -s tests      # 14 tests
CHROME_BIN=... python3 qa/selftest.py      # Playwright QA: 9 steps, 0 console errors
python3 bench/run_benchmark.py --browser   # bench/results.json
```

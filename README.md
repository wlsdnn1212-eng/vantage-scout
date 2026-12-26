# VANTAGE — pre-match tactical intelligence for Cloud9 VALORANT

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Cloud9 × JetBrains: Sky's The Limit Hackathon 2026 — Category 1 (VAL/GC): VALORANT Tactical Scouting, Utility Placement & Operator Profiler**

> Every cast has a signature.

VANTAGE turns the official GRID VALORANT event feeds and the ability-position supplement into coach-readable spatial evidence:
where an opponent places utility on every map and side, who holds the Operator and when, and which setups you can break —
with the sample size behind every claim.

* **Live demo (single file, offline):** [`single.html`](single.html) · open with
  `https://htmlpreview.github.io/?https://raw.githubusercontent.com/wlsdnn1212-eng/vantage-scout/main/single.html`
* **Report:** [`docs/VANTAGE_Report.pdf`](docs/VANTAGE_Report.pdf) (10 pages)
* **Pitch deck:** [`docs/VANTAGE_Pitch_Deck.pdf`](docs/VANTAGE_Pitch_Deck.pdf) (10 slides, 16:9)
* **Demo video (≤3 min):** [`docs/VANTAGE_Demo.mp4`](docs/VANTAGE_Demo.mp4) · Google Drive mirror in the Devpost submission
* **AI workflow write-up:** [`AI_SHOWCASE.md`](AI_SHOWCASE.md)

---

## What it does

| View | What a coach gets |
| --- | --- |
| **Utility Map** | Cast-position heat per team × map × side × agent × ability (400-unit grid, 8-connected hotspots), mean aim arrows, official callout labels, round coverage, median cast time, win-rate context and 95% Wilson intervals. 14 placeable abilities are prioritised, then Recon → Smoke → Flash → Stall → Mobility → Ultimate. |
| **Operator Profiler** | Operator kills by angle, round-time bucket and map; **possession** read from the freeze-time full-state inventory (held at round start), holder & agent split, win-rate while holding, kill heat per map & side. |
| **Anti-Strat** | The opponent's top placeable setups on the chosen map & side, each with a curated playbook note (labelled as a prior), a round-context pressure test, and a **ban-priority** table: round win-rate with vs without each agent in the composition. |
| **Self-Scout** | The same engine on Cloud9 and Cloud9 GC: a predictability index, the most repeated tells (share × √rounds) and what to change per tell. |
| **Method** | Definitions, limits and reproducibility, in the app. |

Dataset in the shipped aggregate: **856 GRID VALORANT series · 2,081 maps (1,983 valid) · 1.34M casts · 40,623 valid rounds ·
160 teams · 38 events · 13 maps · 111 abilities · 32 patches** — 53,498 heat groups, 809,385 grid cells, 130,123 hotspots,
284,102 kills, 8,191 Operator kills, 15,651 round-start Operator holds.

## Quick start

```bash
# 1) the dashboard alone — no build, no server, no keys
open single.html                       # or via htmlpreview (see link above)

# 2) rebuild everything from the GRID data (data is never committed)
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter ../stl-hackathon-2026-grid-starter
export STL_DATA_DIR=../stl-hackathon-2026-grid-starter
python3 -m vantage.extract --workers 4   # 857 feeds + 856 supplements → cache/derived/*.csv.gz
python3 -m vantage.extract_op            # Operator possession pass
python3 -m vantage.aggregate             # → demo/data.json (13.5 MB)
python3 demo/build_single.py --links demo/links.json   # → single.html (5.9 MB self-contained)
python3 -m unittest discover -s tests    # 14 tests
python3 bench/run_benchmark.py --browser # → bench/results.json
CHROME_BIN=/path/to/chrome python3 qa/selftest.py      # Playwright QA + screenshots
```

Dependencies: Python 3.12 + `zstandard` (pipeline) and `reportlab`, `pillow`, `pymupdf` (docs builders only);
the dashboard is vanilla JS with no runtime dependency. Playwright + a Chromium binary for QA/benchmark.

## How it works (the short version)

1. **extract** — stream each GRID series feed (skip lines by substring before `json.loads`), pull kills (with `weaponKills`),
   the round timeline, bomb plants and full-state snapshots; join the ability-position supplement on `grid_event_id`
   (99.7% `ok` quality; `gap_exceeded` uses the nearer frame, `missing_after` the extrapolated point).
2. **round attribution** — a cast belongs to the round whose **round-start (freeze-time)** timestamp precedes it, so
   buy-phase placements are *0 s of the round they set up* instead of leaking into the previous round (this moved 52k casts;
   casts after round end fell from 21% to 0.6%).
3. **aggregate** — per `team × map × side × agent × ability`: 400-unit grid, 8-connected flood-fill hotspots
   (centroid cell, casts, distinct rounds, median cast time, mean aim vector), round coverage, win context, phase histogram,
   top casters. Operator profile from kill events + freeze-time inventory. Ban table from round win-rate with/without each agent.
4. **render** — `demo/app.js` draws the minimap, blurred heat layer, hotspots, aim arrows and callouts on a `<canvas>`;
   `demo/build_single.py` inlines CSS/JS, fonts (data URIs), 43 WebP images and the aggregate (gzip+base64, decoded with
   `DecompressionStream`), producing a 5.9 MB `single.html` that works offline.
5. **evidence** — unit tests, benchmark, Playwright QA, report, deck, narrated video.

### Honest limits (also on the Method tab)

* **Cast positions are not landing positions.** GRID does not record where an ability lands; every heat cell is the caster's
  interpolated position at cast, aim is shown separately and landing inference is deliberately out of scope.
* **Round win-rate context is descriptive, not causal.**
* Small samples are shown with their n; the headline share carries a 95% Wilson interval; the readout says "small sample"
  under 8 casts.
* 2025 VCT Americas movement is sampled at 1 Hz (flagged per cast); Summit has 3 games; only GRID-valid sessions are aggregated.
* Map calibration (world bounds ↔ minimap silhouette) was checked against cast samples: 11/13 maps at 95–100% inside the
  silhouette mask (Bind 87%, Abyss 87%).

## Repository layout

```
vantage/                 Python pipeline (stdlib + zstandard)
  extract.py             GRID feed + ability supplement → casts / kills / rounds
  extract_op.py          Operator possession (freeze-time full-state inventory)
  aggregate.py           heat groups, hotspots, Operator profile, ban table, payload
  abilities.py           utility taxonomy (Placeable → … → Ultimate)
  paths.py               STL_DATA_DIR / cache locations
  data/                  trimmed valorant-api metadata (maps, callouts, agents) + map calibration
scripts/                 build_static_assets.py, calibrate_maps.py
demo/                    dashboard source (index.html, styles.css, app.js, img/, fonts/) + data.json + build_single.py
single.html              the submitted, self-contained demo (5.9 MB)
tests/                   unittest (14 cases)
bench/                   run_benchmark.py + results.json
qa/                      selftest.py + shots/ (8 screenshots)
docs/                    VANTAGE_Report.pdf, VANTAGE_Pitch_Deck.pdf, VANTAGE_Demo.mp4
evidence/jetbrains/      PyCharm Community inspection run log
```

## JetBrains tooling & AI workflow — plainly

* **JetBrains tool used:** **PyCharm Community 2025.3** (build `PY-253.28294.336`, JBR 21.0.8) was downloaded and run
  against the `vantage` package with its headless inspection engine (`bin/inspect.sh`) and the committed profile
  `.idea/inspectionProfiles/Vantage.xml`. PyCharm loaded the profile and started analysis; the sandbox that built the
  project caps a process's data segment at 2 GB, so the JVM ran out of memory before writing a report.
  The run log is committed at `evidence/jetbrains/pycharm_inspect_run.log`. The UI's numeric typeface is **JetBrains Mono**.
* **Not used:** Junie, JetBrains Air.
* **AI workflow:** the pipeline, aggregate, dashboard and documents were built by an AI coding agent working against the
  real data; the decisive loop was *run → look at the rendered page/data → fix what the data exposed* (see `AI_SHOWCASE.md`).

## Data licence & credits

* **GRID esports data** (`val/`, `val-ability-supplements/`, `meta/`) is © GRID eSports GmbH / Riot Games, Inc. and is licensed
  to hackathon participants for building, demoing and judging this project **during the hackathon only**. It is **not
  redistributed here**: this repo ships only aggregated, derived numbers (`demo/data.json`, `single.html`) and reads raw
  feeds from a local clone via `STL_DATA_DIR`. `*.zst`, `*.jsonl`, `stl-hackathon-2026-grid-starter/` and `cache/` are git-ignored.
* **Map silhouettes, callout coordinates, agent icons and ability text** come from the public [valorant-api.com](https://valorant-api.com)
  catalogue. VALORANT is a trademark of Riot Games, Inc.; this project is not endorsed by Riot Games or Cloud9.
* Fonts: **Inter** (SIL OFL) and **JetBrains Mono** (SIL OFL).
* Code: MIT — see [LICENSE](LICENSE). Third-party components and data notices: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

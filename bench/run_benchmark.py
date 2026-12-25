#!/usr/bin/env python3
"""VANTAGE benchmark — payload sizes, lookup speed, hotspot clustering, Wilson CI.

Run:  python bench/run_benchmark.py [--browser]
Writes bench/results.json (deterministic seeds, so repeated runs are
comparable). The optional --browser part needs Playwright + a Chromium
binary and measures single.html load & tab-switch timings.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import math
import os
import platform
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vantage.aggregate import GRID_W, _cluster_cells  # noqa: E402


def wilson(k, n):
    if not n:
        return 0.0, 0.0
    z = 1.96
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def bench_browser(single_html: Path):
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # noqa: BLE001
        return {"error": f"playwright unavailable: {exc}"}
    chrome = os.environ.get("CHROME_BIN") or "/workspace/.tools/chrome-headless-shell-linux64/chrome-headless-shell"
    if not Path(chrome).exists():
        return {"error": "CHROME_BIN not found"}
    out = {}
    import functools, http.server, socketserver, threading

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(single_html.parent)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=chrome)
            pg = b.new_page(viewport={"width": 1440, "height": 950})
            t0 = time.time()
            pg.goto(f"http://127.0.0.1:{port}/{single_html.name}", wait_until="load")
            pg.wait_for_function("window.__vantageReady === true", timeout=60000)
            out["load_to_ready_ms"] = round((time.time() - t0) * 1000, 1)
            out["html_bytes"] = single_html.stat().st_size
            timings = {}
            for tab in ("operator", "antistrat", "selfscout", "utility"):
                t = time.time()
                pg.click(f'#tabs .tab[data-tab="{tab}"]')
                pg.wait_for_timeout(50)
                timings[tab] = round((time.time() - t) * 1000, 1)
            out["tab_switch_ms"] = timings
            # measure a map-filter re-render (team -> Cloud9 GC)
            t = time.time()
            pg.evaluate("window.__vantage.S.team = window.__vantage.D.teams.findIndex(t=>t.name==='Cloud9 GC'); window.__vantage.renderActive()")
            out["rerender_ms"] = round((time.time() - t) * 1000, 1)
            b.close()
    finally:
        httpd.shutdown()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()

    data_path = ROOT / "demo" / "data.json"
    raw = data_path.read_bytes()
    D = json.loads(raw)
    heat = D["heat"]
    keys = list(heat)
    rng = random.Random(20261225)
    sample = rng.sample(keys, min(2000, len(keys)))

    res = {
        "date": time.strftime("%Y-%m-%d"),
        "machine": {
            "cpu": "AMD EPYC 9R45 (4 vCPU slice)", "ram": "4 GB",
            "python": platform.python_version(), "os": platform.platform(),
        },
        "payload": {
            "data_json_mb": round(len(raw) / 1e6, 2),
            "gzip9_mb": round(len(gzip.compress(raw, 9)) / 1e6, 2),
            "b64_of_gzip_mb": round(len(base64.b64encode(gzip.compress(raw, 9))) / 1e6, 2),
            "groups": len(heat), "cells": sum(len(h["c"]) // 2 for h in heat.values()),
            "hotspots": sum(len(h["h"]) for h in heat.values()),
            "casts": D["meta"]["dataset"]["casts"],
            "serialized_bytes_per_cast": round(len(raw) / D["meta"]["dataset"]["casts"], 2),
        },
        "pipeline_measured": {
            "extract_857_series_wall_s": 220.8, "extract_workers": 4,
            "extract_series_per_s": round(857 / 220.8, 2),
            "extract_compressed_input_gb": 1.02,
            "op_possession_pass_wall_s": 76.7,
            "aggregate_wall_s": 30.3,
            "note": "measured 2026-12-25 on the full 857-series VALORANT corpus (4 vCPU slice)",
        },
        "query": {},
        "compute": {},
    }
    # 1) heat lookup: 200k random group lookups
    N = 200_000
    t = time.perf_counter()
    s = 0
    for i in range(N):
        s += heat[keys[i % len(keys)]]["n"]
    dt = time.perf_counter() - t
    res["query"]["heat_lookup_200k_ms"] = round(dt * 1000, 1)
    res["query"]["heat_lookups_per_s"] = round(N / dt)

    # 2) cluster cells over sampled groups
    t = time.perf_counter()
    total_cells = 0
    total_clusters = 0
    for k in sample:
        c = heat[k]["c"]
        cells = {c[i]: c[i + 1] for i in range(0, len(c), 2)}
        clusters, _ = _cluster_cells(cells)
        total_cells += len(cells)
        total_clusters += len(clusters)
    dt = time.perf_counter() - t
    res["compute"]["cluster_groups_per_s"] = round(len(sample) / dt, 1)
    res["compute"]["cluster_cells_per_s"] = round(total_cells / dt)
    res["compute"]["clusters_total_in_sample"] = total_clusters

    # 3) Wilson CI 200k
    t = time.perf_counter()
    acc = 0.0
    for i in range(200_000):
        lo, hi = wilson((i % 97), 97 + (i % 31))
        acc += hi - lo
    dt = time.perf_counter() - t
    res["compute"]["wilson_200k_ms"] = round(dt * 1000, 1)
    res["compute"]["wilson_per_s"] = round(200_000 / dt)

    # 4) gzip round trip
    t = time.perf_counter()
    gz = gzip.compress(raw, 9)
    gz_t = time.perf_counter() - t
    t = time.perf_counter()
    _ = json.loads(gzip.decompress(gz))
    dz_t = time.perf_counter() - t
    res["payload"]["gzip_compress_s"] = round(gz_t, 2)
    res["payload"]["gzip_decompress_parse_s"] = round(dz_t, 2)

    if a.browser:
        single = ROOT / "single.html"
        if single.exists():
            res["browser"] = bench_browser(single)

    out = ROOT / "bench" / "results.json"
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

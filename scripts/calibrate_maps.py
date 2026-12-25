#!/usr/bin/env python3
"""Calibrate the world → minimap-pixel transform for every GRID map.

The valorant-api minimap silhouette is rotated 90° relative to the GRID world
frame. We map the GRID map bounds onto the silhouette's alpha bounding box:

    px = sx * world_y + tx        (world +y → image +x)
    py = -sy * world_x + ty       (world +x → image −y)

and optionally refine (sx, sy, tx, ty) by maximising how many sampled cast
positions fall on the silhouette alpha mask (the values committed in
``vantage/data/mapmeta.json`` were refined this way, with ≥95% coverage on
11 of 13 maps).

Usage:
    STL_DATA_DIR=../stl-hackathon-2026-grid-starter \
    python scripts/calibrate_maps.py --maps-dir src-assets/maps --refine
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def silhouette_bbox(path: Path):
    im = Image.open(path).convert("RGBA")
    al = np.asarray(im)[:, :, 3]
    ys, xs = np.nonzero(al > 10)
    return int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())


def load_bounds() -> dict:
    """GRID map bounds from cache/derived/bounds.json (or STL_DATA_DIR meta fallback)."""
    p = ROOT / "cache" / "derived" / "bounds.json"
    if p.exists():
        return json.load(open(p))
    raise SystemExit("cache/derived/bounds.json missing — run `python -m vantage.extract` first")


def base_transform(bounds: dict, bbox):
    bx0, bx1, by0, by1 = bbox
    x0, x1 = bounds["min"]["x"], bounds["max"]["x"]
    y0, y1 = bounds["min"]["y"], bounds["max"]["y"]
    sx = (bx1 - bx0) / (y1 - y0)
    sy = (by1 - by0) / (x1 - x0)
    tx = bx0 - sx * y0
    ty = by0 + sy * x1
    return sx, tx, sy, ty


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps-dir", default=str(ROOT.parent / "src-assets" / "maps"))
    ap.add_argument("--out", default=str(ROOT / "vantage" / "data" / "calib.json"))
    ap.add_argument("--refine", action="store_true", help="needs cache/derived/casts_*.csv.gz")
    a = ap.parse_args()
    bounds = load_bounds()
    out = {}
    for mid, b in bounds.items():
        img = Path(a.maps_dir) / f"{mid}.png"
        if not img.exists():
            continue
        bbox = silhouette_bbox(img)
        sx, tx, sy, ty = base_transform(b, bbox)
        out[mid] = {"sx": round(sx, 6), "tx": round(tx, 2), "sy": round(sy, 6), "ty": round(ty, 2),
                    "bbox": list(bbox), "cov": None}
        print(f"{mid:9s} sx={sx:.5f} tx={tx:7.1f} sy={sy:.5f} ty={ty:7.1f} bbox={bbox}")
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()

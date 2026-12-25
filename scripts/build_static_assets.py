#!/usr/bin/env python3
"""Build static metadata + downscaled map / agent images for VANTAGE.

Sources (public, no API key):
  * https://valorant-api.com/v1/maps    -> map names, callouts, minimap icons
  * https://valorant-api.com/v1/agents  -> agent icons, ability names/descriptions

The minimap PNGs are resized to 640 px WebP files; world→pixel calibration is
taken from ``calib.json`` (produced by ``scripts/calibrate_maps.py`` against
GRID cast positions).

Usage:
    python scripts/build_static_assets.py --src src-assets --out repo
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from PIL import Image

MAPS = ["haven", "lotus", "split", "ascent", "pearl", "bind", "sunset",
        "icebox", "fracture", "corrode", "breeze", "abyss", "summit"]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="src-assets")
    ap.add_argument("--out", required=True, help="directory that becomes the repo root")
    ap.add_argument("--map-px", type=int, default=640)
    ap.add_argument("--agent-px", type=int, default=72)
    a = ap.parse_args()
    src = Path(a.src)
    out = Path(a.out)
    (out / "vantage" / "data").mkdir(parents=True, exist_ok=True)
    (out / "demo" / "img").mkdir(parents=True, exist_ok=True)

    maps_api = {m["displayName"].lower(): m for m in json.load(open(src / "maps.json"))["data"]}
    calib = json.load(open(src / "calib.json"))
    mapmeta = []
    for mid in MAPS:
        m = maps_api[mid]
        im = Image.open(src / "maps" / f"{mid}.png").convert("RGBA")
        w, h = im.size
        im2 = im.resize((a.map_px, a.map_px), Image.LANCZOS)
        im2.save(out / "demo" / "img" / f"map_{mid}.webp", "WEBP", quality=84, method=6)
        c = calib[mid]
        k = a.map_px / 1024.0
        calls = []
        for cl in m.get("callouts") or []:
            loc = cl["location"]
            calls.append([round(loc["x"], 1), round(loc["y"], 1),
                          cl.get("superRegionName", ""), cl.get("regionName", "")])
        bbox = c.get("bbox")
        view = [round(bbox[0] * k, 1), round(bbox[1] * k, 1), round(bbox[2] * k, 1), round(bbox[3] * k, 1)] if bbox else None
        mapmeta.append({
            "id": mid,
            "name": m["displayName"],
            "img": f"map_{mid}.webp",
            "size": a.map_px,
            "tf": {"sx": round(c["sx"] * k, 6), "tx": round(c["tx"] * k, 2),
                   "sy": round(c["sy"] * k, 6), "ty": round(c["ty"] * k, 2)},
            "view": view,
            "callouts": calls,
        })
    json.dump(mapmeta, open(out / "vantage" / "data" / "mapmeta.json", "w"), separators=(",", ":"))

    agents_api = json.load(open(src / "agents.json"))["data"]
    agentmeta = []
    for ag in agents_api:
        aid = ag["displayName"].lower()
        safe = aid.replace("/", "_")
        icon = out / "demo" / "img" / f"agent_{safe}.webp"
        if not icon.exists():
            try:
                import urllib.request
                url = ag.get("displayIcon")
                if url:
                    data = urllib.request.urlopen(
                        urllib.request.Request(url, headers={"User-Agent": "vantage-asset-build"}), timeout=60).read()
                    tmp = out / "demo" / "img" / f"_tmp_{safe}.png"
                    tmp.write_bytes(data)
                    im = Image.open(tmp).convert("RGBA")
                    im.thumbnail((a.agent_px, a.agent_px), Image.LANCZOS)
                    im.save(icon, "WEBP", quality=82, method=6)
                    tmp.unlink()
            except Exception as exc:  # noqa: BLE001
                print("agent icon failed", aid, exc)
        abil = []
        for ab in ag.get("abilities") or []:
            abil.append({
                "key": norm(ab.get("displayName", "")),
                "name": ab.get("displayName", ""),
                "desc": (ab.get("description") or "").strip(),
                "slot": ab.get("slot", ""),
            })
        agentmeta.append({"id": aid, "name": ag["displayName"], "icon": f"agent_{safe}.webp", "abilities": abil})
    json.dump(agentmeta, open(out / "vantage" / "data" / "agentmeta.json", "w"), separators=(",", ":"))
    print("maps", len(mapmeta), "agents", len(agentmeta))


if __name__ == "__main__":
    main()

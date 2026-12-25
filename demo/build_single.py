#!/usr/bin/env python3
"""Bundle the VANTAGE dashboard into one self-contained ``single.html``.

Inlines CSS, JS, fonts (data URIs), map/agent images (base64 WebP) and the
aggregate payload (gzip + base64, decoded in the browser with
DecompressionStream). No network requests, no server.

Usage:
    python demo/build_single.py [--out ../single.html] [--links links.json]
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import mimetypes
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def data_uri(path: Path) -> str:
    raw = path.read_bytes()
    if path.suffix == ".woff2":
        mime = "font/woff2"
    elif path.suffix == ".webp":
        mime = "image/webp"
    else:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent / "single.html"))
    ap.add_argument("--links", default="", help="optional JSON file with repo/report/deck/video/ai URLs")
    a = ap.parse_args()

    html = (HERE / "index.html").read_text(encoding="utf-8")
    css = (HERE / "styles.css").read_text(encoding="utf-8")
    js = (HERE / "app.js").read_text(encoding="utf-8")

    # fonts → data URIs inside CSS
    def font_repl(m):
        f = HERE / "fonts" / m.group(1)
        return f"url('{data_uri(f)}')" if f.exists() else m.group(0)

    css = re.sub(r"url\('fonts/([^']+)'\)", font_repl, css)

    # images → JS object
    imgs = {}
    for p in sorted((HERE / "img").glob("*.webp")):
        imgs[p.stem] = data_uri(p)

    # data payload → gzip + base64
    data_raw = (HERE / "data.json").read_bytes()
    data_gz = gzip.compress(data_raw, 9)
    data_b64 = base64.b64encode(data_gz).decode("ascii")

    links = {}
    if a.links:
        links = json.loads(Path(a.links).read_text(encoding="utf-8"))

    boot = (
        "<script>\n"
        f"window.__VANTAGE_B64__ = \"{data_b64}\";\n"
        f"window.__VANTAGE_IMG__ = {json.dumps(imgs, separators=(',', ':'))};\n"
        f"window.__VANTAGE_LINKS__ = {json.dumps(links, separators=(',', ':'))};\n"
        "</script>\n"
    )

    html = html.replace('<link rel="stylesheet" href="styles.css">', "<style>\n" + css + "\n</style>")
    html = html.replace('<script src="app.js"></script>', boot + "<script>\n" + js + "\n</script>")

    out = Path(a.out)
    out.write_text(html, encoding="utf-8")
    print(f"single.html -> {out} ({out.stat().st_size / 1e6:.2f} MB; data gz {len(data_gz) / 1e6:.2f} MB; imgs {len(imgs)})")


if __name__ == "__main__":
    main()

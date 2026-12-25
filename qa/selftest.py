#!/usr/bin/env python3
"""Headless QA for single.html — data decode, filters, tabs, mobile, screenshots.

Usage:
  CHROME_BIN=/path/to/chrome python qa/selftest.py
(if CHROME_BIN is unset, Playwright's bundled Chromium is used)

Writes screenshots to qa/shots/ and prints a JSON summary; exits non-zero on
any failed assertion or console error.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "qa", "shots")
CHROME = os.environ.get("CHROME_BIN") or None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main() -> int:
    os.makedirs(SHOTS, exist_ok=True)
    httpd, port = serve()
    url = f"http://127.0.0.1:{port}/single.html"
    errors, failed = [], []
    summary = {}

    def check(cond, msg):
        if not cond:
            failed.append(msg)
        return cond

    with sync_playwright() as pw:
        kw = {"executable_path": CHROME} if CHROME and os.path.exists(CHROME) else {}
        browser = pw.chromium.launch(**kw)
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="load")
        page.wait_for_function("window.__vantageReady === true || window.__vantageError", timeout=60000)
        page.wait_for_timeout(900)
        err = page.evaluate("window.__vantageError || null")
        check(err is None, f"bootstrap error: {err}")

        # 1 ── default view
        scope = page.inner_text("#scopeText")
        check("G2 Esports" in scope and "Haven" in scope and "Defense" in scope, f"default scope wrong: {scope!r}")
        rep = page.inner_text("#report")
        check("of casts land in their" in rep, "report big-stat missing")
        check("coach readout" in rep.lower(), "coach readout missing")
        check(page.locator("#utilList .utilrow").count() > 10, "utility list too short")
        summary["default_util"] = page.inner_text("#report .uh-name")
        summary["report_len"] = len(rep)
        # canvas must not be blank
        nonblank = page.evaluate("""() => {
          const c = document.getElementById('mapCanvas');
          const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
          let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 60) n++;
          return n / (d.length / 4);
        }""")
        check(nonblank > 0.05, f"canvas looks blank ({nonblank:.3f})")
        summary["canvas_ink_frac"] = round(nonblank, 3)
        page.screenshot(path=os.path.join(SHOTS, "01_utility_default.png"))

        # 2 ── team search → Cloud9 GC
        page.click("#teamBtn")
        page.fill("#teamSearch", "cloud9")
        page.wait_for_timeout(200)
        opts = page.locator("#teamList button").all_inner_texts()
        check(len(opts) == 2 and any("Cloud9 GC" in o for o in opts), f"team search failed: {opts}")
        page.locator("#teamList button", has_text="Cloud9 GC").first.click()
        page.wait_for_timeout(500)
        check("Cloud9 GC" in page.inner_text("#scopeText"), "team switch failed")
        page.screenshot(path=os.path.join(SHOTS, "02_cloud9_gc.png"))

        # 3 ── side + map + utility
        page.click('#sideSeg button[data-side="a"]')
        page.wait_for_timeout(400)
        check("Attack" in page.inner_text("#scopeText"), "side switch failed")
        page.click("#mapBtn")
        page.locator("#mapList button", has_text="Lotus").click()
        page.wait_for_timeout(500)
        check("Lotus" in page.inner_text("#scopeText"), "map switch failed")
        n_rows = page.locator("#utilList .utilrow").count()
        check(n_rows > 3, f"no utilities on Cloud9 GC Lotus attack ({n_rows})")
        first_name = page.locator("#utilList .utilrow .un").first.inner_text()
        page.locator("#utilList .utilrow").first.click()
        page.wait_for_timeout(400)
        check(page.inner_text("#report .uh-name") == first_name, "utility click did not update report")
        # category chip filter
        page.locator('#catChips button[data-cat="Smoke"]').click()
        page.wait_for_timeout(250)
        cats = page.locator("#utilList .utilrow").count()
        page.locator('#catChips button[data-cat="All"]').click()
        # search filter
        page.fill("#utilSearch", "trap")
        page.wait_for_timeout(200)
        check(page.locator("#utilList .utilrow").count() < n_rows, "utility search did not filter")
        page.fill("#utilSearch", "")
        page.wait_for_timeout(150)
        summary["cloud9gc_lotus_attack_utils"] = n_rows
        summary["smoke_utils"] = cats
        page.screenshot(path=os.path.join(SHOTS, "03_cloud9gc_lotus_attack.png"))

        # 4 ── Operator tab
        page.click('#tabs .tab[data-tab="operator"]')
        page.wait_for_timeout(600)
        kp = page.inner_text("#opKpis")
        check("OPERATOR KILLS" in kp.upper(), "operator KPI missing")
        check(page.locator("#opReport .optable tr").count() >= 3, "operator map table missing")
        summary["op_readout"] = page.inner_text("#opReport .readout")[:180]
        page.screenshot(path=os.path.join(SHOTS, "04_operator.png"))

        # 5 ── Anti-strat tab
        page.click('#tabs .tab[data-tab="antistrat"]')
        page.wait_for_timeout(600)
        check(page.locator("#asCards .ascard").count() >= 1, "anti-strat cards missing")
        check("Playbook" in page.inner_text("#asCards"), "playbook note missing")
        check(page.locator("#asBan tr").count() >= 2, "ban table missing")
        page.screenshot(path=os.path.join(SHOTS, "05_antistrat.png"))

        # 6 ── Self-scout tab
        page.click('#tabs .tab[data-tab="selfscout"]')
        page.wait_for_timeout(600)
        check("Cloud9" in page.inner_text("#ssCtx"), "self-scout ctx missing")
        check(page.locator("#ssTells .tell").count() >= 5, "self-scout tells missing")
        page.click('#ssSeg button[data-ss="Cloud9 GC"]')
        page.wait_for_timeout(500)
        check("Cloud9 GC" in page.inner_text("#ssCtx"), "self-scout roster switch failed")
        page.screenshot(path=os.path.join(SHOTS, "06_selfscout.png"))

        # 7 ── Method tab
        page.click('#tabs .tab[data-tab="method"]')
        page.wait_for_timeout(400)
        mt = page.inner_text("#tab-method")
        check("Honest limits" in mt and "PyCharm" in mt or "JetBrains" in mt, "method content missing")
        check(page.locator("#methodLinks a").count() >= 4, "method links missing")
        page.screenshot(path=os.path.join(SHOTS, "07_method.png"))

        # 8 ── hover tooltip on canvas
        page.click('#tabs .tab[data-tab="utility"]')
        page.wait_for_timeout(500)
        box = page.locator("#mapCanvas").bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        page.wait_for_timeout(200)
        page.mouse.move(box["x"] + box["width"] * 0.42, box["y"] + box["height"] * 0.55)
        page.wait_for_timeout(200)

        # 9 ── mobile viewport: no horizontal overflow
        mob = browser.new_page(viewport={"width": 390, "height": 844})
        mob.on("pageerror", lambda e: errors.append("mobile: " + str(e)))
        mob.goto(url, wait_until="load")
        mob.wait_for_function("window.__vantageReady === true", timeout=60000)
        mob.wait_for_timeout(700)
        ovf = mob.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check(ovf <= 2, f"mobile horizontal overflow {ovf}px")
        mob.screenshot(path=os.path.join(SHOTS, "08_mobile.png"), full_page=False)
        mob.close()

        summary["console_errors"] = errors
        check(len(errors) == 0, f"console errors: {errors[:3]}")
        browser.close()
    httpd.shutdown()

    summary["failed"] = failed
    summary["ok"] = len(failed) == 0
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

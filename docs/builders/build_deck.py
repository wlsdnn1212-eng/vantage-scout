# -*- coding: utf-8 -*-
"""Build docs/VANTAGE_Pitch_Deck.pdf — 10 slides, 16:9 (960 × 540 pt)."""
import json
import os
import sys

from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dr_pdf as D  # noqa: E402

REPO_DIR = os.path.dirname(os.path.dirname(HERE))  # repo root (docs/builders → repo)
SHOTS = os.path.join(REPO_DIR, "qa", "shots")
OUT = os.path.join(REPO_DIR, "docs", "VANTAGE_Pitch_Deck.pdf")

D.register_fonts()
DATA = json.load(open(os.path.join(REPO_DIR, "demo", "data.json"), encoding="utf-8"))
RES = json.load(open(os.path.join(REPO_DIR, "bench", "results.json"), encoding="utf-8"))
DS = DATA["meta"]["dataset"]
Q = DATA["meta"]["quality"]
PL = RES["payload"]
BR = RES.get("browser", {})
GRID = DATA["grid"]

SW, SH = 960, 540
M = 54
TOTAL = 10
NAVY, NAVY_D = D.NAVY, D.NAVY_DEEP
TEAL, TEAL_B, TEAL_L, TEAL_D = D.TEAL, D.TEAL_B, D.TEAL_L, D.TEAL_D
GRAY, GRAY_L, LGRAY, INK, PAPER = D.GRAY, D.GRAY_L, D.LGRAY, D.INK, D.PAPER
WHITE, AMBER, AMBER_L, GREEN, GREEN_L, RED, RED_L, COVER_MUT = (
    D.WHITE, D.AMBER, D.AMBER_L, D.GREEN, D.GREEN_L, D.RED, D.RED_L, D.COVER_MUT)
LIGHT_INK = HexColor("#9FB2C6")


def callout_of(mi, cid):
    g = GRID
    cx, cy = cid % g["w"], cid // g["w"]
    wx = cx * g["cell"] - g["offset"] + g["cell"] / 2
    wy = cy * g["cell"] - g["offset"] + g["cell"] / 2
    m = DATA["maps"][mi]
    c = min(m["callouts"], key=lambda c: (c[0] - wx) ** 2 + (c[1] - wy) ** 2)
    sup, rn = c[2], c[3]
    if rn.lower() == "site":
        return f"{sup} Site"
    if sup in ("A", "B", "C", "D"):
        return f"{sup} {rn}"
    if sup == "Mid":
        return "Mid " + rn
    return rn


def team_idx(name):
    return next(i for i, t in enumerate(DATA["teams"]) if t["name"] == name)


def find_util(agent, ab):
    return next(i for i, u in enumerate(DATA["utils"]) if u["a"] == agent and u["ab"] == ab)


G2 = team_idx("G2 Esports")
C9 = team_idx("Cloud9")
MH = next(i for i, m in enumerate(DATA["maps"]) if m["id"] == "haven")
raz = DATA["heat"][f"{G2}|{MH}|d|{find_util('vyse', 'razorvine')}"]
raz_top = callout_of(MH, raz["h"][0][0])
raz_share = raz["h"][0][1] / raz["n"]
g2den = DATA["rounds_den"][f"{G2}|{MH}|d"]
op_h = DATA["op"]["heat"][f"{G2}|{MH}|d"]
op_t = DATA["op"]["team"][str(G2)]
top_holder = DATA["players"][op_t["hold"][0][0]]["name"]
top_holder_ag = DATA["agents"][op_t["ag"][0][0]]["name"]
ban = DATA["ban"][f"{G2}|d"]
banrows = []
for ag, v in ban.items():
    wr_, ww_, or_, ow_ = v
    if or_ < 3:
        continue
    banrows.append((DATA["agents"][int(ag)]["name"], wr_, ww_ / wr_ * 100, ow_ / or_ * 100, (ww_ / wr_ - ow_ / or_) * 100))
banrows.sort(key=lambda x: -x[4])

# Cloud9 predictability quick recompute
c9_heat = [(k, H) for k, H in DATA["heat"].items() if k.split("|")[0] == str(C9)]
wsum = wr = 0.0
cand = []
for k, H in c9_heat:
    if H["n"] < 4 or H["r"] < 3 or not H["h"]:
        continue
    share = H["h"][0][1] / H["n"]
    wsum += share * H["r"]
    wr += H["r"]
    cand.append((share * (H["r"] ** 0.5), share, H, k))
cand.sort(key=lambda x: -x[0])
C9_PRED = wsum / wr * 100

C = canvas.Canvas(OUT, pagesize=(SW, SH))
C.setTitle("VANTAGE — Sky's The Limit 2026 pitch deck (Jinwoo Ok)")
C.setAuthor("Jinwoo Ok")
C.setSubject("VANTAGE — pre-match tactical intelligence for Cloud9 VALORANT")


def T(x, y, s, font="Inter", size=14, color=INK, align="left"):
    C.setFont(font, size)
    C.setFillColor(color)
    if align == "center":
        C.drawCentredString(x, y, s)
    elif align == "right":
        C.drawRightString(x, y, s)
    else:
        C.drawString(x, y, s)


def W(x, y_top, maxw, text, font="Inter", size=12, leading=17, color=INK, max_lines=None, align="left"):
    words = text.split()
    lines, cur = [], ""
    for wd in words:
        t = wd if not cur else cur + " " + wd
        if D.pdfmetrics.stringWidth(t, font, size) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if max_lines:
        lines = lines[:max_lines]
    yy = y_top
    for ln in lines:
        T(x, yy, ln, font, size, color, align)
        yy -= leading
    return yy


def BG(color):
    C.setFillColor(color)
    C.rect(0, 0, SW, SH, fill=1, stroke=0)


def chrome(n, label, dark=False):
    col = COVER_MUT if dark else GRAY_L
    T(M, SH - 26, label.upper(), "Inter-Sb", 8, col)
    T(SW - M, SH - 26, "VANTAGE  ·  SKY'S THE LIMIT 2026  ·  CATEGORY 1 (VAL/GC)", "Inter-Sb", 7.5, col, "right")
    C.setStrokeColor(HexColor("#22405E") if dark else LGRAY)
    C.setLineWidth(0.6)
    C.line(M, SH - 34, SW - M, SH - 34)
    T(M, 20, "Jinwoo Ok  ·  github.com/wlsdnn1212-eng/vantage-scout", "Inter", 7.5, col)
    T(SW - M, 20, "%02d / %d" % (n, TOTAL), "Inter-Sb", 8, col, "right")


def chip(x, y, w, h, text, fill, tcol, font="Inter-Sb", size=8.4):
    C.setFillColor(fill)
    C.roundRect(x, y, w, h, h / 2, fill=1, stroke=0)
    T(x + w / 2, y + h / 2 - size * 0.34, text, font, size, tcol, "center")


def box(x, y, w, h, fill=WHITE, stroke=LGRAY, radius=10, lw=0.8):
    C.setFillColor(fill)
    C.setStrokeColor(stroke)
    C.setLineWidth(lw)
    C.roundRect(x, y, w, h, radius, fill=1, stroke=1)


def stat(x, y, val, lab, sub=None, vsize=26, dark=False, accent=TEAL_B):
    C.setFillColor(accent)
    C.roundRect(x, y + 8, 26, 3, 1.5, fill=1, stroke=0)
    T(x, y - 14, val, "Disp-B", vsize, WHITE if dark else NAVY)
    T(x, y - 30, lab, "Inter-Md", 9, COVER_MUT if dark else GRAY)
    if sub:
        T(x, y - 43, sub, "Inter", 8, COVER_MUT if dark else GRAY_L)


def title(kicker, head, sub=None, light=False):
    T(M, SH - 70, kicker.upper(), "Inter-Sb", 9, TEAL_B if light else TEAL_D)
    T(M, SH - 104, head, "Disp-B", 31, WHITE if light else NAVY)
    if sub:
        T(M, SH - 128, sub, "Inter", 12, LIGHT_INK if light else GRAY)


def shot(path, x, y, w, h, border=True):
    if not os.path.exists(path):
        return None
    ir = ImageReader(path)
    iw, ih = ir.getSize()
    s = min(w / iw, h / ih)
    dw, dh = iw * s, ih * s
    dx = x + (w - dw) / 2
    dy = y + (h - dh) / 2
    if border:
        C.setFillColor(HexColor("#06121F"))
        C.roundRect(dx - 3, dy - 3, dw + 6, dh + 6, 6, fill=1, stroke=0)
    C.drawImage(path, dx, dy, width=dw, height=dh, mask="auto")
    return (dx, dy, dw, dh)


# ═══════════════════════════════════════════════════════════════════════ slides
def s01():
    BG(NAVY_D)
    C.setStrokeColor(HexColor("#16324F"))
    C.setLineWidth(1)
    for r in (200, 280, 360, 440):
        C.circle(SW + 30, SH - 20, r, fill=0, stroke=1)
    C.setFillColor(TEAL_B)
    C.rect(M, SH - 60, 40, 3, fill=1, stroke=0)
    T(M, SH - 80, "CLOUD9 × JETBRAINS  ·  SKY'S THE LIMIT HACKATHON 2026", "Inter-Sb", 8.4, HexColor("#9FD8CF"))
    T(M, SH - 94, "CATEGORY 1 (VAL/GC)  ·  VALORANT TACTICAL SCOUTING · UTILITY PLACEMENT & OPERATOR PROFILER", "Inter-Md", 7.6, COVER_MUT)
    T(M - 2, SH - 210, "VANTAGE", "Disp-Blk", 86, WHITE)
    T(M, SH - 250, "Every cast has a signature.", "Inter-Md", 21, HexColor("#C7D5E3"))
    C.setFillColor(TEAL_B)
    C.rect(M, SH - 276, 56, 2.4, fill=1, stroke=0)
    W(M, SH - 298, 470,
      "Pre-match tactical intelligence for Cloud9 VALORANT: where every opponent places utility on every map and side, "
      "who holds the Operator, and which setups you can break — with the sample size behind every claim.",
      "Inter", 11, 16, LIGHT_INK, max_lines=3)
    stat(M, SH - 366, f"{DS['casts']/1e6:.2f}M", "ability casts located", f"{DS['games_valid']:,} valid maps · {DS['rounds_valid']:,} rounds", 24, dark=True)
    stat(M + 150, SH - 366, f"{DS['series_total']}", "GRID series", "VCT Americas · Masters · GC", 24, dark=True)
    stat(M + 290, SH - 366, f"{DS['teams']}", "teams", f"{DS['events']} events · 13 maps · 32 patches", 24, dark=True)
    stat(M + 420, SH - 366, f"{DS['groups']:,}", "heat groups", f"{DS['hotspot_clusters']:,} hotspots", 24, dark=True)
    T(M, 100, "SUBMITTED BY", "Inter-Sb", 7.4, HexColor("#9FD8CF"))
    T(M, 82, "Jinwoo Ok", "Inter-B", 15, WHITE)
    T(M, 67, "Seoul  ·  25 December 2026  ·  solo entry", "Inter", 9, HexColor("#C7D5E3"))
    T(M, 50, "SOURCE  github.com/wlsdnn1212-eng/vantage-scout     DEMO  single.html (5.9 MB, offline, embedded data)", "Inter", 8, COVER_MUT)
    C.showPage()


def s02():
    BG(WHITE)
    chrome(2, "01 · The problem")
    title("01 · The problem", "Coaches scrub VOD to find where the wires go.", "")
    left = [
        ("Hours of manual VOD review", "Before every match, analysts track where opponents put trapwires, alarm bots, walls and smokes — frame by frame.", RED, RED_L),
        ("Spreadsheet chaos", "Pick/ban notes, warding habits and 'they always hold X' live in tabs and memory, not in evidence.", AMBER, AMBER_L),
        ("Operator secrets", "Who buys it, who holds it, which angle and which second of the round — usually a guess until a cast.", TEAL_D, TEAL_L),
        ("A read must be defensible", "“They like A” is not a game plan. “54% of 141 casts at C Window, 85 rounds” is.", NAVY, PAPER),
    ]
    y = SH - 150
    for name, desc, col, bg in left:
        box(M, y - 58, 548, 62, bg, col, 10, 0.8)
        C.setFillColor(col)
        C.roundRect(M, y - 58, 4, 62, 2, fill=1, stroke=0)
        T(M + 16, y - 24, name, "Inter-B", 12.5, NAVY)
        W(M + 16, y - 40, 516, desc, "Inter", 9.4, 12.0, GRAY, max_lines=2)
        y -= 72
    box(SW - M - 264, SH - 440, 264, 330, NAVY_D, NAVY_D, 12, 0.8)
    T(SW - M - 244, SH - 154, "THE QUESTIONS VANTAGE ANSWERS", "Inter-Sb", 8, HexColor("#9FD8CF"))
    qs = ["Where does their Sentinel put utility on this map, on this side?",
          "Who is on the Operator — and at which second of the round?",
          "What do we run to break their default setup?",
          "Where is our own play too predictable?"]
    yy = SH - 188
    for q in qs:
        C.setFillColor(TEAL_B)
        C.circle(SW - M - 238, yy + 3, 2.2, fill=1, stroke=0)
        yy = W(SW - M - 226, yy, 210, q, "Disp-B", 15.5, 19, WHITE, max_lines=3) - 12
    T(SW - M - 244, SH - 418, "one screen · one file · real GRID data", "Inter-MdI", 9.5, TEAL_B)
    C.showPage()


def s03():
    BG(NAVY_D)
    chrome(3, "02 · The product", dark=True)
    title("02 · The product", "Four views. One scout pack.", "VANTAGE is a single self-contained HTML page — no server, no login, no keys.", light=True)
    tiles = [
        ("Utility Map", "Heat of cast positions per team × map × side × agent × ability. Hotspots, aim vectors, official callout labels, round coverage, phase histogram.", TEAL_B),
        ("Operator Profiler", "Operator kills by angle and round time; possession read from freeze-time inventory: hold %, holder, agent split, win while holding.", AMBER),
        ("Anti-Strat", "Top three placeable setups with playbook notes, a round-context pressure test, and a ban-priority table (win rate with vs without each agent).", GREEN),
        ("Self-Scout", "The same engine on Cloud9 and Cloud9 GC: predictability index, top repeated tells, and what to change per tell.", HexColor("#A78BFA")),
    ]
    x0, y0 = M, SH - 372
    tw, th, gap = 205, 170, 14
    for i, (name, desc, col) in enumerate(tiles):
        x = x0 + i * (tw + gap)
        box(x, y0, tw, th, HexColor("#122235"), HexColor("#23425F"), 12, 0.8)
        C.setFillColor(col)
        C.roundRect(x + 14, y0 + th - 20, 30, 3, 1.5, fill=1, stroke=0)
        T(x + 14, y0 + th - 42, f"0{i+1}", "Mono", 11, col)
        T(x + 14, y0 + th - 68, name, "Disp-B", 19, WHITE)
        W(x + 14, y0 + th - 90, tw - 28, desc, "Inter", 8.8, 12.0, LIGHT_INK, max_lines=6)
    # bottom strip: one-line evidence of the product
    strip = [("5.9 MB", "single.html — offline, no server, embedded data"),
             ("0", "console errors in Playwright QA"),
             ("922 ms", "load → interactive"),
             ("14 / 14", "unit tests pass")]
    for i, (v, l) in enumerate(strip):
        x = M + i * 214
        T(x, 150, v, "Disp-B", 20, TEAL_B)
        W(x, 130, 196, l, "Inter", 8.0, 10.4, COVER_MUT, max_lines=1)
    T(M, 84, "FILTERS  team · map · side · agent · ability · category      LAYERS  heat · aim · callouts · spots", "Inter-Md", 9, COVER_MUT)
    T(M, 68, "EVIDENCE  casts · distinct rounds · series · 95% Wilson CI · median cast time · win-rate context", "Inter-Md", 9, COVER_MUT)
    C.showPage()


def s04():
    BG(WHITE)
    chrome(4, "03 · Data")
    title("03 · Data", "Official GRID telemetry, fully aggregated.", "")
    stats = [
        ("856", "GRID VAL series", "817 valid series"),
        ("2,081", "maps in the corpus", "1,983 valid"),
        ("1.34M", "ability casts with x/y/aim", "99.7% ok quality"),
        ("40,623", "valid rounds", "160 teams · 38 events"),
        ("8,191", "Operator kills", "15,651 round-start holds"),
        ("13.5 MB", "aggregate payload", "→ 5.9 MB single.html"),
    ]
    for i, (v, l, s) in enumerate(stats):
        x = M + (i % 3) * 148
        y = SH - 176 - (i // 3) * 82
        stat(x, y, v, l, s, vsize=25)
    # right: what comes in / out
    x = 524
    box(x, 262, 382, 148, PAPER, LGRAY, 12, 0.8)
    T(x + 16, 388, "WHAT GOES IN", "Inter-Sb", 8.5, TEAL_D)
    for idx, line in enumerate([
        "GRID series feeds — kills, rounds, plants, full states (857 files, 1.02 GB zst)",
        "Ability-position supplement — cast position, aim, velocity, quality (856 files)",
        "meta/ — teams, players, rosters, games, tournaments",
    ]):
        W(x + 16, 368 - idx * 27, 350, "•  " + line, "Inter", 8.4, 11.0, INK, max_lines=2)
    box(x, 96, 382, 148, PAPER, LGRAY, 12, 0.8)
    T(x + 16, 222, "WHAT COMES OUT", "Inter-Sb", 8.5, TEAL_D)
    for idx, line in enumerate([
        f"{DS['groups']:,} heat groups · {PL['cells']:,} grid cells · {DS['hotspot_clusters']:,} hotspots",
        "Operator profile per team, map, side + ban-rate table",
        "single.html: 13.5 MB → 3.87 MB gzip → 5.15 MB base64, decoded in ~0.9 s",
    ]):
        W(x + 16, 202 - idx * 27, 350, "•  " + line, "Inter", 8.4, 11.0, INK, max_lines=2)
    T(M, 82, "LICENCE  GRID data is used for the hackathon only and is never committed — the repo ships aggregates; raw feeds read from a local clone (STL_DATA_DIR).", "Inter", 7.8, GRAY)
    T(M, 68, "PUBLIC  map silhouettes, callout coordinates and agent icons from valorant-api.com. VALORANT © Riot Games; not endorsed.", "Inter", 7.8, GRAY)
    T(M, 54, "GATES  only GRID-valid sessions; 0.3% non-ok casts fall back to nearest frame and stay counted; buy-phase casts attributed to the round they set up (0 s).", "Inter", 7.8, GRAY)
    C.showPage()


def s05():
    BG(NAVY_D)
    chrome(5, "04 · Methodology", dark=True)
    title("04 · Methodology", "How a pixel becomes a tendency.", "No black box: every number on the screen is a count, a share or an interval.", light=True)
    steps = [
        ("01", "Cast → grid", "In-grid cast position from the GRID supplement, binned on a 400-unit (4 m) grid over the map bounds."),
        ("02", "Cells → hotspots", "8-connected flood fill per team × map × side × agent × ability. A hotspot: centroid, casts, rounds, median time, mean aim."),
        ("03", "Evidence", "Round coverage = rounds with ≥1 cast ÷ rounds on that map & side. 95% Wilson CI on the share. Win-rate when cast vs baseline."),
        ("04", "Operator", "Kills attributed by weapon. Possession = operator item in the freeze-time full-state inventory → hold %, holder, agent, win rate."),
        ("05", "Anti-strat", "Placeable-first setup cards + curated playbook notes (labelled priors) + ban table: win rate with vs without each agent."),
    ]
    y = SH - 160
    for num, head, body in steps:
        box(M, y - 58, 560, 62, HexColor("#122235"), HexColor("#23425F"), 9, 0.7)
        T(M + 12, y - 30, num, "Mono", 11, TEAL_B)
        T(M + 44, y - 30, head, "Inter-B", 11.2, WHITE)
        W(M + 44, y - 44, 505, body, "Inter", 8.2, 10.6, LIGHT_INK, max_lines=2)
        y -= 72
    # right: formula card
    x = 640
    box(x, 150, 266, 300, HexColor("#122235"), HexColor("#23425F"), 12, 0.8)
    T(x + 16, 424, "TWO DECISIONS THAT MATTER", "Inter-Sb", 8.2, HexColor("#9FD8CF"))
    W(x + 16, 402, 234, "Round attribution", "Inter-B", 12, 15, WHITE)
    W(x + 16, 384, 234,
      "A third of utility is placed in the buy phase. We attach each cast to the round whose freeze-time start precedes it → "
      "buy-phase placement = 0 s of the round it sets up. Casts after round end fall from 21% to 0.6%.",
      "Inter", 8.4, 11.2, LIGHT_INK, max_lines=7)
    W(x + 16, 292, 234, "Cast ≠ landing", "Inter-B", 12, 15, WHITE)
    W(x + 16, 274, 234,
      "GRID does not record where an ability lands. VANTAGE shows cast position + aim vector and says so — landing inference is "
      "deliberately out of scope.",
      "Inter", 8.4, 11.2, LIGHT_INK, max_lines=5)
    C.showPage()


def s06():
    BG(WHITE)
    chrome(6, "05 · Live example — utility")
    title("05 · Live example", "G2 · Haven Defense · Vyse Razorvine", "")
    shot(os.path.join(SHOTS, "01_utility_default.png"), M, 62, 600, 392)
    x = 672
    T(x, 398, "WHAT THE COACH READS", "Inter-Sb", 8.5, TEAL_D)
    W(x, 352, 234, f"{raz_share*100:.0f}%", "Disp-B", 42, 44, NAVY)
    W(x, 322, 234, f"of casts land in their #1 spot — {raz_top}", "Inter-Md", 10.5, 13.5, INK, max_lines=2)
    rows = [
        (f"{raz['h'][0][1]} casts · {raz['h'][0][2]} rounds · 95% CI 48–60%", TEAL_B),
        (f"{raz['r']} of {g2den[0]} rounds on this map & side ({raz['r']/g2den[0]*100:.0f}%)", TEAL_B),
        (f"median {raz['h'][0][3]} s — placed in the buy phase", AMBER),
        (f"win when cast {raz['w']/raz['r']*100:.0f}% vs {g2den[1]/g2den[0]*100:.0f}% baseline (descriptive)", GRAY),
        (f"#2 spot {callout_of(MH, raz['h'][1][0])} {raz['h'][1][1]/raz['n']*100:.0f}% · #3 {callout_of(MH, raz['h'][2][0])} {raz['h'][2][1]/raz['n']*100:.0f}%", GRAY),
    ]
    yy = 288
    for txt, col in rows:
        C.setFillColor(col)
        C.circle(x + 3, yy + 3, 2.2, fill=1, stroke=0)
        yy = W(x + 14, yy, 220, txt, "Inter", 8.6, 11.2, INK, max_lines=2) - 5
    T(x, 140, "Under the hood", "Inter-B", 10, NAVY)
    W(x, 124, 234, "400-unit cast grid → 8-connected hotspots → round coverage, Wilson CI, median time, mean aim.", "Inter", 8.2, 10.8, GRAY, max_lines=3)
    T(M, 52, "single.html — live, offline, no server. Filters: team · map · side · agent · ability · category.", "Inter", 8, GRAY)
    C.showPage()


def s07():
    BG(NAVY_D)
    chrome(7, "06 · Live example — Operator profiler", dark=True)
    title("06 · Operator profiler", "Who holds it, where, and when.", "Kills by weapon attribution + possession from freeze-time inventory.", light=True)
    shot(os.path.join(SHOTS, "04_operator.png"), 400, 52, 505, 330)
    x = M
    T(x, 386, "G2 ESPORTS · HAVEN · DEFENSE", "Inter-Sb", 8.0, TEAL_B)
    W(x, 354, 320, f"{op_h['n']}", "Disp-B", 34, 36, WHITE)
    W(x, 328, 320, f"Operator kills · {op_h['n']/g2den[0]*100:.1f} per 100 rounds", "Inter", 9.2, 11.6, LIGHT_INK, max_lines=2)
    W(x, 290, 320, f"{op_h['rh']} of {g2den[0]}", "Disp-B", 28, 30, WHITE)
    W(x, 264, 320, f"rounds start with an Operator in hand ({op_h['rh']/g2den[0]*100:.0f}%) · win {op_h['rw']/op_h['rh']*100:.0f}% vs {g2den[1]/g2den[0]*100:.0f}%", "Inter", 9.0, 11.6, LIGHT_INK, max_lines=2)
    W(x, 222, 320, f"{top_holder}", "Disp-B", 24, 26, WHITE)
    W(x, 198, 320, f"top holder ({top_holder_ag}) · {op_t['hold'][0][1]} rounds team-wide", "Inter", 9.0, 11.6, LIGHT_INK, max_lines=2)
    W(x, 160, 320, "Possession ≠ kills: reading the inventory at round live separates 'buys it' from 'lands it'.", "Inter-MdI", 9, 12, TEAL_B, max_lines=3)
    C.showPage()


def s08():
    BG(WHITE)
    chrome(8, "07 · Anti-strat & self-scout")
    title("07 · Anti-strat & self-scout", "Break their default. Hide yours.", "")
    shot(os.path.join(SHOTS, "05_antistrat.png"), M, 150, 400, 262)
    shot(os.path.join(SHOTS, "06_selfscout.png"), M + 414, 150, 400, 262)
    T(M, 134, "Anti-Strat — setup cards + playbook + ban priority", "Inter-Sb", 8.4, TEAL_D)
    T(M + 414, 134, f"Self-Scout — Cloud9 predictability {C9_PRED:.0f}%", "Inter-Sb", 8.4, TEAL_D)
    # ban strip (bottom left half)
    T(M, 112, "BAN PRIORITY · G2 ESPORTS · DEFENSE", "Inter-Sb", 7.8, GRAY)
    yy = 96
    for nm, wr_, wwith, wout, delta in banrows[:4]:
        T(M, yy, nm, "Inter-B", 9.2, NAVY)
        T(M + 96, yy, f"{wwith:.0f}% with · {wout:.0f}% without (n={wr_} with)", "Mono", 8.0, GRAY)
        T(M + 396, yy, f"{delta:+.0f} pts", "Inter-B", 9.2, GREEN if delta > 0 else RED, "right")
        yy -= 17
    # tells strip (bottom right half)
    T(M + 414, 112, "CLOUD9 TOP TELLS · SHARE × √ROUNDS", "Inter-Sb", 7.8, GRAY)
    yy = 96
    for score, share, H, k in cand[:4]:
        _, mi, sd, ui = k.split("|")
        u = DATA["utils"][int(ui)]
        m = DATA["maps"][int(mi)]
        T(M + 414, yy, f"{u['aName']} {u['name']} — {m['name']} {'Atk' if sd == 'a' else 'Def'}", "Inter-B", 9.2, NAVY)
        T(M + 414 + 250, yy, f"{share*100:.0f}% at {callout_of(int(mi), H['h'][0][0])}", "Mono", 8.0, GRAY)
        T(M + 814, yy, f"{H['r']} rds", "Mono", 8.0, GRAY, "right")
        yy -= 17
    C.showPage()


def s09():
    BG(NAVY_D)
    chrome(9, "08 · Engineering & validation", dark=True)
    title("08 · Engineering", "Evidence beats assertion.", "The repo ships its own tests, benchmark and QA.", light=True)
    rows = [
        ("Pipeline", f"extract 221 s · Operator pass 77 s · aggregate 30 s (4 vCPU, 1.02 GB zstd)"),
        ("Tests", "14 / 14 unittest — grid ↔ world, clustering, phase buckets, Wilson CI, payload invariants"),
        ("Browser QA", "Playwright: 9 steps, 0 console errors, mobile 390 px no overflow"),
        ("Load → ready", f"{BR.get('load_to_ready_ms', '~920')} ms · tab switch 79–151 ms · re-render 8 ms"),
        ("Lookups / clustering", f"{RES['query']['heat_lookups_per_s']:,} lookups/s · {RES['compute']['cluster_groups_per_s']:,.0f} groups/s"),
        ("Payload", f"{PL['data_json_mb']} MB → {PL['gzip9_mb']} MB gzip → {PL['b64_of_gzip_mb']} MB base64 · 10.1 bytes/cast"),
    ]
    y = SH - 162
    for k, v in rows:
        box(M, y - 34, 556, 40, HexColor("#122235"), HexColor("#23425F"), 8, 0.7)
        T(M + 12, y - 20, k, "Inter-B", 10, TEAL_B)
        W(M + 132, y - 20, 410, v, "Inter", 8.8, 11, WHITE, max_lines=1)
        y -= 46
    # honest box right
    x = 640
    box(x, 96, 266, 348, HexColor("#122235"), HexColor("#23425F"), 12, 0.8)
    T(x + 16, 420, "HONEST LIMITS", "Inter-Sb", 8.2, AMBER)
    lims = [
        "Cast position, not landing — GRID does not record landing; we don't infer it.",
        "Win-rate context is descriptive, not causal.",
        "Small samples shown with n; Wilson CI on the headline share.",
        "2025 VCT Americas is 1 Hz movement; quality flag kept per cast.",
        "PyCharm Community 2025.3 installed; headless inspection ran with committed profile but the 2 GB sandbox ran out of memory before the report — log committed in evidence/jetbrains/.",
        "No Junie or JetBrains Air used. UI numerals: JetBrains Mono.",
    ]
    yy = 396
    for l in lims:
        yy = W(x + 16, yy, 236, "•  " + l, "Inter", 8.0, 10.6, LIGHT_INK, max_lines=3) - 3
    C.showPage()


def s10():
    BG(WHITE)
    chrome(10, "09 · Roadmap & links")
    title("09 · Next", "From scout pack to match-day tool.", "")
    left = [
        ("Landing model", "Fit per-ability throw curves on GRID damage events → estimated detonation spots, labelled as modelled."),
        ("Match-day pipeline", "The extractor runs in seconds on a new feed; refresh the scout sheet before veto."),
        ("Patch & composition drift", "Aggregate already carries patch and comps — add drift views and comp filters."),
        ("Coach loop", "Star a spot, export a one-page scout sheet per opponent."),
    ]
    y = SH - 168
    for name, desc in left:
        box(M, y - 62, 400, 68, PAPER, LGRAY, 10, 0.8)
        T(M + 16, y - 24, name, "Inter-B", 12, NAVY)
        W(M + 16, y - 40, 370, desc, "Inter", 9.0, 11.6, GRAY, max_lines=2)
        y -= 78
    x = 500
    box(x, 70, 406, 322, NAVY_D, NAVY_D, 14, 0.8)
    T(x + 20, 366, "TRY IT", "Inter-Sb", 8.4, HexColor("#9FD8CF"))
    links = [
        ("Live demo", "single.html — 5.9 MB, offline"),
        ("Repository", "github.com/wlsdnn1212-eng/vantage-scout"),
        ("Report", "docs/VANTAGE_Report.pdf — 10 pages"),
        ("Pitch deck", "docs/VANTAGE_Pitch_Deck.pdf"),
        ("Video", "demo video ≤3 min"),
        ("AI workflow story", "AI_SHOWCASE.md"),
    ]
    yy = 342
    for a, b in links:
        T(x + 20, yy, a, "Inter-B", 9.6, WHITE)
        T(x + 136, yy, b, "Mono", 8.0, LIGHT_INK)
        yy -= 24
    W(x + 20, 180, 366,
      "VANTAGE turns 1.34 million real VALORANT ability casts and 15,651 Operator holds into the three questions a coach asks before a match.",
      "Inter-MdI", 10.5, 14.5, TEAL_B, max_lines=4)
    C.showPage()


def main():
    for fn in (s01, s02, s03, s04, s05, s06, s07, s08, s09, s10):
        fn()
    C.save()
    print("built", OUT)


if __name__ == "__main__":
    main()

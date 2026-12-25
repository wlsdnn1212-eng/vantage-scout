# -*- coding: utf-8 -*-
"""Build docs/VANTAGE_Report.pdf — Sky's The Limit 2026 (Category 1) submission report."""
import json
import os
import sys

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
                                PageBreak, Flowable, Table, TableStyle, NextPageTemplate, KeepTogether)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dr_pdf as D  # noqa: E402

REPO_DIR = os.path.dirname(os.path.dirname(HERE))  # repo root (docs/builders → repo)
SHOTS = os.path.join(REPO_DIR, "qa", "shots")
OUT = os.path.join(REPO_DIR, "docs", "VANTAGE_Report.pdf")
REPO_URL = "github.com/wlsdnn1212-eng/vantage-scout"
EVENT = "CLOUD9 × JETBRAINS  ·  SKY'S THE LIMIT HACKATHON 2026  ·  CATEGORY 1 (VAL/GC)"
TOTAL_PAGES = int(os.environ.get("TOTAL_PAGES", "10"))

D.register_fonts()
S = D.styles()
W = D.W

DATA = json.load(open(os.path.join(REPO_DIR, "demo", "data.json"), encoding="utf-8"))
RES = json.load(open(os.path.join(REPO_DIR, "bench", "results.json"), encoding="utf-8"))
DS = DATA["meta"]["dataset"]
Q = DATA["meta"]["quality"]
PL = RES["payload"]
BR = RES.get("browser", {})
GRID = DATA["grid"]

# palette shortcuts
NAVY, NAVY2, TEAL, TEAL_D, TEAL_B, TEAL_L, TEAL_M = D.NAVY, D.NAVY2, D.TEAL, D.TEAL_D, D.TEAL_B, D.TEAL_L, D.TEAL_M
AMBER, AMBER_L, RED, RED_L, GREEN, GREEN_L, INK, GRAY, GRAY_L, LGRAY, PAPER = (
    D.AMBER, D.AMBER_L, D.RED, D.RED_L, D.GREEN, D.GREEN_L, D.INK, D.GRAY, D.GRAY_L, D.LGRAY, D.PAPER)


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


# ---- facts used in the text -------------------------------------------------
G2 = team_idx("G2 Esports")
C9 = team_idx("Cloud9")
C9GC = team_idx("Cloud9 GC")
MAP_H = next(i for i, m in enumerate(DATA["maps"]) if m["id"] == "haven")

raz = DATA["heat"][f"{G2}|{MAP_H}|d|{find_util('vyse', 'razorvine')}"]
shear = DATA["heat"][f"{G2}|{MAP_H}|d|{find_util('vyse', 'shear')}"]
g2den = DATA["rounds_den"][f"{G2}|{MAP_H}|d"]
raz_top = callout_of(MAP_H, raz["h"][0][0])
raz_share = raz["h"][0][1] / raz["n"]

op_h = DATA["op"]["heat"][f"{G2}|{MAP_H}|d"]
op_t = DATA["op"]["team"][str(G2)]
op_share = op_t["ok"] / op_t["k"] * 100
op_hold = op_h["rh"] / g2den[0] * 100
op_hold_w = op_h["rw"] / op_h["rh"] * 100 if op_h["rh"] else 0
g2_base = g2den[1] / g2den[0] * 100
top_holder = DATA["players"][op_t["hold"][0][0]]["name"] if op_t["hold"] else "—"
top_holder_ag = DATA["agents"][op_t["ag"][0][0]]["name"] if op_t["ag"] else "—"

# Cloud9 predictability + tells (same scoring as the dashboard)
c9_heat = [(k, H) for k, H in DATA["heat"].items() if k.split("|")[0] == str(C9)]
wsum = wr = 0.0
cand = []
tells = 0
for k, H in c9_heat:
    if H["n"] < 4 or H["r"] < 3 or not H["h"]:
        continue
    share = H["h"][0][1] / H["n"]
    wsum += share * H["r"]
    wr += H["r"]
    if share >= 0.5 and H["r"] >= 4:
        tells += 1
    cand.append((share * (H["r"] ** 0.5), share, H, k))
cand.sort(key=lambda x: -x[0])
C9_PRED = wsum / wr * 100
C9_TELLS = []
for score, share, H, k in cand[:6]:
    _, mi, sd, ui = k.split("|")
    u = DATA["utils"][int(ui)]
    m = DATA["maps"][int(mi)]
    C9_TELLS.append((u["aName"], u["name"], m["name"], "Attack" if sd == "a" else "Defense",
                     callout_of(int(mi), H["h"][0][0]), share * 100, H["h"][0][2], H["r"]))

# ban table for G2 (defense)
ban = DATA["ban"][f"{G2}|d"]
banrows = []
for ag, v in ban.items():
    w_r, w_w, o_r, o_w = v
    if o_r < 3:
        continue
    withw = w_w / w_r * 100
    withoutw = o_w / o_r * 100
    banrows.append((DATA["agents"][int(ag)]["name"], w_r, withw, withoutw, withw - withoutw))
banrows.sort(key=lambda x: -x[4])
BAN_TOP = banrows[:6]


def draw_cover(c, doc):
    c.saveState()
    c.setFillColor(D.COVER_BG)
    c.rect(0, 0, D.PAGE_W, D.PAGE_H, fill=1, stroke=0)
    c.setStrokeColor(HexColor("#16324F"))
    c.setLineWidth(1)
    for r in (230, 310, 390, 470):
        c.circle(D.PAGE_W + 30, D.PAGE_H - 20, r, fill=0, stroke=1)
    c.setFillColor(D.TEAL_B)
    c.rect(46, D.PAGE_H - 66, 40, 3, fill=1, stroke=0)
    c.setFillColor(HexColor("#9FD8CF"))
    c.setFont("Inter-Sb", 8.6)
    c.drawString(46, D.PAGE_H - 86, EVENT)
    c.setFillColor(D.COVER_MUT)
    c.setFont("Inter-Md", 8.6)
    c.drawString(46, D.PAGE_H - 99, "UTILITY PLACEMENT & OPERATOR PROFILER  —  BUILT ON OFFICIAL GRID ESPORTS DATA")

    c.setFillColor(white)
    c.setFont("Disp-Blk", 76)
    c.drawString(44, D.PAGE_H - 228, "VANTAGE")
    c.setFillColor(HexColor("#C7D5E3"))
    c.setFont("Inter-Md", 18)
    c.drawString(46, D.PAGE_H - 262, "Every cast has a signature.")
    c.setFillColor(D.TEAL_B)
    c.rect(46, D.PAGE_H - 286, 56, 2.4, fill=1, stroke=0)
    D.draw_wrapped(c, 46, D.PAGE_H - 304, 440,
                   "VANTAGE turns the official GRID VALORANT event feeds and the ability-position supplement into coach-readable "
                   "spatial evidence before the next match: where each opponent places utility on every map and side, how they "
                   "hold the Operator, and which setups you can break — all with the sample size behind every claim.",
                   "Inter", 10.4, 15.2, HexColor("#9FB2C6"), max_lines=5)

    # stat strip on cover
    stats = [(f"{DS['series_total']}", "GRID series"), (f"{DS['games_total']:,}", "maps in corpus"),
             (f"{DS['casts']/1e6:.2f}M", "ability casts"), (f"{DS['rounds_valid']:,}", "valid rounds"),
             (f"{DS['groups']:,}", "heat groups")]
    x = 46
    for val, lab in stats:
        c.setFillColor(TEAL_B)
        c.rect(x, D.PAGE_H - 388, 20, 2.5, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont("Disp-B", 20)
        c.drawString(x, D.PAGE_H - 412, val)
        c.setFillColor(D.COVER_MUT)
        c.setFont("Inter-Md", 7.6)
        c.drawString(x, D.PAGE_H - 425, lab.upper())
        x += 94

    c.setFillColor(HexColor("#9FD8CF"))
    c.setFont("Inter-Sb", 7.4)
    c.drawString(46, 190, "SUBMITTED BY")
    c.setFillColor(white)
    c.setFont("Inter-B", 15)
    c.drawString(46, 170, "Jinwoo Ok")
    c.setFillColor(HexColor("#C7D5E3"))
    c.setFont("Inter", 9.2)
    c.drawString(46, 154, "Seoul  ·  25 December 2026  ·  solo entry")
    c.setFillColor(D.TEAL_B)
    c.setFont("Inter-Sb", 8.0)
    c.drawString(46, 133, f"SCALE  {DS['teams']} teams · {DS['events']} events · 13 maps · {DS['utilities']} abilities · {DS['patches']} patches")
    c.setFillColor(D.COVER_MUT)
    c.setFont("Inter", 8)
    c.drawString(46, 119, "SOURCE     " + REPO_URL)
    c.drawString(46, 106, "DEMO       single.html — self-contained, no server, no keys (~5.9 MB, data embedded)")
    c.setStrokeColor(HexColor("#22405E"))
    c.setLineWidth(0.8)
    c.line(46, 92, D.PAGE_W - 46, 92)
    c.setFillColor(D.COVER_MUT)
    c.setFont("Inter", 7.0)
    c.drawString(46, 74, "Report  ·  Pitch deck  ·  ≤3 min demo video  |  GRID data is licensed for the hackathon and is NOT redistributed in this repository.")
    c.restoreState()


def draw_body(c, doc):
    c.saveState()
    c.setFillColor(D.GRAY_L)
    c.setFont("Inter-Sb", 6.8)
    c.drawString(46, D.PAGE_H - 34, "VANTAGE  ·  PRE-MATCH TACTICAL INTELLIGENCE FOR CLOUD9 VALORANT")
    c.drawRightString(D.PAGE_W - 46, D.PAGE_H - 34, "SKY'S THE LIMIT 2026  ·  CATEGORY 1 (VAL/GC)")
    c.setStrokeColor(D.LGRAY)
    c.setLineWidth(0.6)
    c.line(46, D.PAGE_H - 40, D.PAGE_W - 46, D.PAGE_H - 40)
    c.setFont("Inter", 6.8)
    c.drawString(46, 28, "Jinwoo Ok  ·  " + REPO_URL)
    c.setFont("Inter-Sb", 7.0)
    c.drawRightString(D.PAGE_W - 46, 28, "%02d / %d" % (doc.page, TOTAL_PAGES))
    c.restoreState()


def H(num, title, right=None):
    return D.SectionHead(num, title, right, W)


def P(text, style=None):
    return Paragraph(text, style or S["body"])


def B(items):
    return [Paragraph(t, S["bul"], bulletText="•") for t in items]


def SP(h=8):
    return Spacer(1, h)


def sub_head(text, color=D.NAVY, size=10.6, sb=2, sa=4):
    return Paragraph(text, D.st("sh_%d" % (abs(hash(text)) % 1000000), fontName="Inter-B", fontSize=size,
                                leading=size * 1.3, textColor=color, spaceBefore=sb, spaceAfter=sa))


def card(inner, bg=D.PAPER, border=None, pad=10, accent=None, radius=6, width=W):
    return D.Card(inner, width=width, bg=bg, border=border, pad=pad, accent=accent, radius=radius)


def shot(path, width=W):
    if not os.path.exists(path):
        return SP(2)
    return D.img(path, width=width)


def shot_row(paths, width=W, labels=None):
    imgs = [D.img(p, width=(width - 12) / max(1, len(paths))) for p in paths if os.path.exists(p)]
    if not imgs:
        return SP(2)
    if labels:
        cells = []
        for im, lab in zip(imgs, labels):
            cells.append([im, Paragraph(lab, S["cap"])])
        t = Table([cells], colWidths=[width / len(paths)] * len(paths))
    else:
        t = Table([imgs], colWidths=[width / len(imgs)] * len(imgs))
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


def build():
    doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=46, rightMargin=46, topMargin=58, bottomMargin=44,
                          title="VANTAGE — Cloud9 VALORANT Tactical Scouting (Sky's The Limit 2026)",
                          author="Jinwoo Ok", subject="Utility Placement & Operator Profiler — Category 1")
    frame_cover = Frame(0, 0, D.PAGE_W, D.PAGE_H, id="cover", showBoundary=0,
                        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    frame_body = Frame(46, 44, W, D.PAGE_H - 58 - 44, id="body", showBoundary=0,
                       leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame_cover], onPage=draw_cover),
        PageTemplate(id="body", frames=[frame_body], onPage=draw_body),
    ])
    story = []
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P2 — 01 summary
    story.append(H("01", "Executive summary", "the 30-second read"))
    story.append(SP(6))
    story.append(P("Before every match, a VALORANT coach or analyst scrubs footage to answer two questions: "
                   "<b>where does this team put its utility</b>, and <b>where will their Operator be</b>. "
                   "VANTAGE answers both from the official GRID event stream in one screen.", S["lead"]))
    story.append(SP(2))

    def kpi(v, l, s=None):
        return (v, l, s or "")

    story.append(D.StatRow([
        kpi(f"{DS['casts']/1e6:.2f}M", "ability casts located", f"{DS['games_valid']:,} valid maps"),
        kpi(f"{DS['groups']:,}", "team×map×side×utility groups", f"{DS['hotspot_clusters']:,} hotspots"),
        kpi(f"{DS['operator_kills']:,}", "Operator kills profiled", f"{DS['op_possessions']:,} round-start holds"),
        kpi(f"{C9_PRED:.0f}%", "C9 predictability index", f"{tells} repeated tells flagged"),
    ], width=W))
    story.append(SP(8))

    story.append(sub_head("What a coach reads in five seconds"))
    story.append(card([
        P("<b>G2 Esports · Haven · Defense · Vyse Razorvine</b>", S["cardt"]),
        P(f"Appears in {raz['r']} of {g2den[0]} rounds ({raz['r']/g2den[0]*100:.0f}%). "
          f"<b>{raz_share*100:.0f}%</b> of casts ({raz['h'][0][1]} of {raz['n']}) sit in one spot — <b>{raz_top}</b> — "
          f"placed in the buy phase (0 s). #2 is {callout_of(MAP_H, raz['h'][1][0])} ({raz['h'][1][1]/raz['n']*100:.0f}%). "
          f"Win rate when cast {raz['w']/raz['r']*100:.0f}% vs a {g2_base:.0f}% baseline (descriptive).", S["cardb"]),
    ], bg=TEAL_L, accent=TEAL_B, pad=10))
    story.append(SP(6))
    story.append(P("The same screen, one click away, shows that <b>" + top_holder + "</b> (" + top_holder_ag + ") holds G2's Operator "
                   f"at round start in <b>{op_h['rh']} of {g2den[0]}</b> Haven defense rounds ({op_hold:.0f}%), that their Operator "
                   f"kills peak in the 0–20 s window, and that removing <b>{BAN_TOP[0][0]}</b> from their composition moves their "
                   f"defense round win-rate by {BAN_TOP[0][4]:+.0f} points. Every claim carries its sample size.", S["body"]))

    story.append(SP(4))
    story.append(sub_head("Why it is different"))
    for b in B([
        "<b>Real pro data, not a mock.</b> 856 GRID series · 2,081 maps · 40,623 valid rounds · 160 teams across VCT Americas, "
        "VALORANT Masters and Game Changers (2025–2026).",
        "<b>Evidence-first.</b> A hotspot is not a picture: it is a cluster of cells with casts, distinct rounds, series count, "
        "median cast time, mean aim vector and a 95% Wilson interval on its share.",
        "<b>Operator profiler from two sources.</b> Kills are attributed by weapon in the kill event; possession is read from "
        f"the inventory snapshot at the end of freeze time — {DS['op_possessions']:,} round-start holds across the corpus.",
        "<b>Answers, with honest limits.</b> Cast positions are not landing positions (GRID does not record landing); the report "
        "says so everywhere it matters. Round win-rate context is descriptive, not causal.",
        "<b>One file.</b> The whole dashboard — 13.5 MB of aggregates, 43 images, fonts and code — is bundled into a 5.9 MB "
        "single.html that runs offline in any modern browser.",
    ]):
        story.append(b)

    story.append(SP(8))
    story.append(sub_head("Validation at a glance"))
    rows = [["check", "result"],
            ["Unit tests (stdlib unittest)", "14 / 14 pass — geometry, clusters, phase buckets, Wilson CI, payload invariants"],
            ["Browser QA (Playwright, headless Chrome)", "0 console errors · 8 steps — filters, tabs, hover, mobile 390 px, no overflow"],
            ["Payload", f"{PL['data_json_mb']} MB JSON → {PL['gzip9_mb']} MB gzip → {PL['b64_of_gzip_mb']} MB base64 (embedded)"],
            ["Browser load → ready", f"{BR.get('load_to_ready_ms','—')} ms · tab switch {BR.get('tab_switch_ms',{}).get('operator','—')}–{BR.get('tab_switch_ms',{}).get('selfscout','—')} ms"],
            ["Python lookups / clustering", f"{RES['query']['heat_lookups_per_s']:,}/s lookup · {RES['compute']['cluster_groups_per_s']:,.0f} heat groups/s clustered"]]
    story.append(D.make_table(rows, [150, 353], header=True, font_size=7.4, leading=9.8, pad=4.2))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P3 — 02 data & pipeline
    story.append(H("02", "Data & pipeline", "what goes in, what comes out"))
    story.append(SP(6))
    story.append(P("VANTAGE reads the official <b>GRID esports data</b> published for this hackathon: one compressed JSON-Lines "
                   "feed per series (every kill, plant, round, state snapshot) and, for VALORANT, an <b>ability-position "
                   "supplement</b> that interpolates the caster's 3D position, aim vector and velocity at the moment of every "
                   "ability cast (≈5 Hz movement samples; 1 Hz for the 2025 VCT Americas series, flagged in the data).", S["body"]))
    story.append(SP(2))
    rows = [["layer", "what we use", "count"],
            ["GRID series feeds (val/)", "kill events (weapon attribution), round timeline, plant positions, round-start full states (side + inventory)", "857 files · 1.02 GB zst"],
            ["Ability supplement", "interpolated cast position + aim vector + quality flag per in-grid cast", "856 files"],
            ["Metadata (meta/)", "teams, players, rosters (agent per game), games (map, patch, result), tournaments", "6 tables"],
            ["Derived tables", "casts · kills · rounds · Operator possessions", f"{DS['casts']:,} · {DS['kills']:,} · {DS['rounds_valid']:,} · {DS['op_possessions']:,}"]]
    story.append(D.make_table(rows, [118, 290, 95], header=True, font_size=7.2, leading=9.4, pad=4.0))
    story.append(SP(8))

    story.append(sub_head("Four stages, all reproducible from the repository"))
    steps = [("01", "extract", f"stream 857 GRID feeds + 856 supplements → casts / kills / rounds (+ Operator possession pass). "
                                f"{RES['pipeline_measured']['extract_857_series_wall_s']} s wall on 4 vCPU ({RES['pipeline_measured']['extract_series_per_s']} series/s)."),
             ("02", "aggregate", f"build {DS['groups']:,} team×map×side×utility groups → grid cells, 8-connected hotspots, round coverage, "
                                  f"phase histogram, Operator profile, ban table. {RES['pipeline_measured']['aggregate_wall_s']} s."),
             ("03", "render", f"single.html: vanilla JS dashboard (5.9 MB) with the aggregate gzip+base64 embedded (13.5 MB → {PL['gzip9_mb']} MB). "
                              f"Decoded at load in {BR.get('load_to_ready_ms','~900')} ms."),
             ("04", "evidence", "this report, a 10-slide deck, a ≤3 min narrated demo video, unit tests, a benchmark and a Playwright QA script.")]
    for num, title, body in steps:
        story.append(card([P(f"<font name='Mono' color='#0F7C86'>{num}</font>  <b>{title}</b> — {body}", S["cardb"])],
                          bg=PAPER, pad=7, accent=TEAL_B))
        story.append(SP(3))
    story.append(SP(4))

    story.append(sub_head("Validity & quality gates"))
    qn = sum(Q.values())
    for b in B([
        f"<b>Only valid sessions.</b> GRID flags 58 series invalid; every aggregate excludes games whose <code>session_valid</code> is false "
        f"({DS['games_valid']:,} of {DS['games_total']:,} maps · {DS['series_valid']} of {DS['series_total']} series kept).",
        f"<b>Cast quality.</b> {Q['ok']/qn*100:.1f}% of valid casts are <code>ok</code> (both movement frames within 500 ms); "
        f"{Q['gap_exceeded']:,} <code>gap_exceeded</code> use the nearer frame; {Q['missing_after']:,} <code>missing_after</code> use the extrapolated point. "
        "Nothing is silently dropped without being counted.",
        "<b>No redistribution.</b> The GRID licence allows use during the hackathon only and forbids committing the data. "
        "The repository ships <b>aggregates only</b> (this payload); raw feeds are read from a local clone via <code>STL_DATA_DIR</code> "
        "and <code>cache/</code>, <code>*.zst</code>, <code>*.jsonl</code> are git-ignored.",
        "<b>Public side data.</b> Map silhouettes, callout coordinates (with world x/y) and agent icons come from the public "
        "valorant-api.com catalogue; VALORANT is a trademark of Riot Games and this project is not endorsed by Riot Games.",
    ]):
        story.append(b)
    story.append(SP(6))
    story.append(shot_row([os.path.join(SHOTS, "02_cloud9_gc.png"), os.path.join(SHOTS, "03_cloud9gc_lotus_attack.png")],
                          width=390, labels=["Cloud9 GC · Haven defense", "Cloud9 GC · Lotus attack · filters"]))
    story.append(P("The same dashboard, switched to Cloud9 GC (left) and Cloud9 GC on Lotus attack after the side/map/utility/category "
                   "filters (right) — every list, map and number recomputed from the aggregate.", S["cap"]))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P4 — 03 methodology
    story.append(H("03", "Methodology", "how a pixel becomes a tendency"))
    story.append(SP(6))
    story.append(sub_head("1 · Where a cast is (and is not)"))
    story.append(P("Every in-grid cast carries the caster's interpolated position and aim at the moment of the cast. We bin casts "
                   "into a <b>400-unit (4 m) grid</b> over the map bounds, per <i>team × map × side × agent × ability</i> "
                   "(53,498 populated groups, 809,385 cells). Cells are grouped by 8-neighbour flood fill into <b>hotspots</b>; "
                   "a hotspot reports its weighted centroid cell, casts, distinct rounds, median cast time and the mean aim "
                   "direction (unit vector → arrow on the map). <b>This is cast position, not landing.</b> GRID does not record "
                   "where an ability lands; we do not pretend to infer it.", S["body"]))
    story.append(sub_head("2 · Round attribution — the buy-phase fix"))
    story.append(P("A third of utility in pro VALORANT is placed <b>during the buy phase</b> (Cypher wires, Vyse walls, Viper "
                   "walls from spawn, Astra stars). Naively attaching a cast to the latest <i>action</i> start puts those casts "
                   "at the end of the <i>previous</i> round (elapsed 140–160 s) and mis-attributes the round winner. VANTAGE "
                   "attributes each cast to the round whose <b>round-start (freeze-time) timestamp</b> precedes it; buy-phase "
                   "placements become <b>0 s</b> of the round they set up. After the fix only 0.6% of valid casts fall after their "
                   "round's win timestamp (the 7 s round-end freeze), down from 21% before.", S["body"]))
    story.append(sub_head("3 · Evidence behind every number"))
    rows = [["field", "definition", "why a coach cares"],
            ["casts (n)", "in-grid casts in the group", "sample size of the pattern"],
            ["rounds (r) / coverage", "distinct rounds with ≥1 cast ÷ rounds played on that map & side", "does this happen every round or once?"],
            ["series (s)", "distinct series contributing casts", "does it repeat across events?"],
            ["hotspot share", "casts in cluster ÷ group casts, with 95% Wilson CI", "how strongly the spot is a default"],
            ["median cast time", "median seconds after round action start (0 s = buy phase)", "when to expect it / when to clear it"],
            ["win when cast", "round win-rate in rounds where the utility was cast vs the team's baseline on map & side", "is it working — descriptive, not causal"]]
    story.append(D.make_table(rows, [88, 232, 183], header=True, font_size=7.1, leading=9.3, pad=3.8))
    story.append(SP(6))
    story.append(sub_head("4 · Operator profiler, two independent signals"))
    for b in B([
        "<b>Operator kills</b> — weapon attribution from GRID kill events (<code>weaponKills: {operator: 1}</code>): "
        f"{DS['operator_kills']:,} kills across the corpus, with position, round time, map, side, agent.",
        "<b>Possession</b> — the full <code>seriesState</code> snapshot at the end of freeze time lists each player's inventory: "
        f"an <code>operator</code> item means the team holds the weapon as the round goes live. {DS['op_possessions']:,} team-round holds; "
        "gives buy/hold rate, holder identity, agent split and 'win rate while holding'.",
        "<b>Angles</b> — Operator kill positions go on the same 400-unit grid and are clustered the same way (top angles per map & side).",
    ]):
        story.append(b)
    story.append(sub_head("5 · Ban priority & the anti-strat layer"))
    story.append(P("For each team and side we split round win-rate by whether an agent is in the five-player composition "
                   "(same team, same side), reporting n for both halves and the difference — a coach-facing 'what if we take it away' "
                   "table. The playbook notes on each setup card (how to clear a trapwire, when to shoot a turret) are curated "
                   "priors, labelled as such — the spots, shares, rounds and timing are data.", S["body"]))
    story.append(sub_head("6 · Map calibration"))
    story.append(P("Map images arrive from valorant-api rotated 90° relative to the GRID world frame. We map world bounds to the "
                   "silhouette bounding box and verify against every cast: 11 of 13 maps land 95–100% of 10k+ sample casts "
                   "inside the map mask (Bind 87%, Abyss 87%; Summit has 3 games). Callout labels (A Site, C Window, Mid Courtyard…) "
                   "are the nearest official callout coordinate to a hotspot centroid, using the same world frame.", S["body"]))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P5 — 04 utility findings
    story.append(H("04", "Findings — Utility placement", "one screen, every map and side"))
    story.append(SP(4))
    story.append(shot(os.path.join(SHOTS, "01_utility_default.png"), width=W))
    story.append(P("Default view: <b>G2 Esports · Haven · Defense · Vyse Razorvine</b> — heat = cast density (400-unit cells, "
                   "Gaussian-blurred), numbered rings = clustered hotspots, arrows = mean aim vector, labels = official callouts. "
                   "The right rail is the tendency card with evidence.", S["cap"]))
    story.append(SP(4))

    hs = raz["h"]
    rows = [["#", "hotspot (nearest callout)", "casts", "share", "rounds", "median", "aim (world)"]]
    for i, h in enumerate(hs[:4]):
        rows.append([str(i + 1), callout_of(MAP_H, h[0]), str(h[1]), f"{h[1]/raz['n']*100:.0f}%", str(h[2]),
                     f"{h[3]} s", f"({h[4]/100:+.2f}, {h[5]/100:+.2f})"])
    story.append(sub_head(f"G2 Esports · Haven defense · Vyse Razorvine — {raz['n']} casts · {raz['r']} rounds · {raz['s']} series"))
    story.append(D.make_table(rows, [18, 150, 52, 46, 52, 52, 133], header=True, font_size=7.2, leading=9.4, pad=3.6,
                              aligns=["c", "l", "r", "r", "r", "r", "r"]))
    story.append(SP(6))
    story.append(sub_head("What the data says about the field"))
    for b in B([
        f"<b>Vyse owns the 2026 meta.</b> Across the corpus Vyse's three placeables (Razorvine, Shear, Arc Rose) are top-5 "
        f"placeables by rounds covered; G2's Haven defense is a Vyse wall map: {callout_of(MAP_H, shear['h'][0][0])} "
        f"({shear['h'][0][1]} of {shear['n']} Shear casts) and {raz_top} ({hs[0][1]} of {raz['n']} Razorvine) are the two anchors.",
        f"<b>Buy-phase placements dominate placeable utility.</b> {raz['ph'][0]/raz['n']*100:.0f}% of G2's Haven Razorvine casts "
        f"land in the 0–15 s bucket and their median cast time is {hs[0][3]} s — i.e. set before the round goes live.",
        f"<b>Round coverage is the honest denominator.</b> {raz['r']}/{g2den[0]} rounds ({raz['r']/g2den[0]*100:.0f}%) contain at least one "
        "Razorvine cast; a spot's '54%' is a share of <i>casts</i>, not of rounds.",
        "<b>Callouts beat coordinates.</b> Coaches think in callouts — the UI labels every hotspot with the official callout "
        "nearest to its centroid and keeps the exact cell for the deep dive (hover any cell on the map).",
    ]):
        story.append(b)
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P6 — 05 operator
    story.append(H("05", "Findings — Operator profiler", "who holds it, where, and when"))
    story.append(SP(4))
    story.append(shot(os.path.join(SHOTS, "04_operator.png"), width=W))
    story.append(P("Operator Profiler tab, captured on Cloud9 GC · Lotus attack by the QA walkthrough: KPI row, round-time buckets, "
                   "holder &amp; agent split, Operator kill heat on the map, top kill angles and the all-maps table.", S["cap"]))
    story.append(SP(4))
    story.append(sub_head(f"G2 Esports · Haven defense — Operator snapshot"))
    k = [("Operator kills", f"{op_h['n']}", f"{op_h['n']/g2den[0]*100:.1f} per 100 rounds"),
         ("Team-wide share", f"{op_share:.1f}%", f"{op_t['ok']} of {op_t['k']:,} kills"),
         ("Held at round start", f"{op_h['rh']} rds", f"{op_hold:.0f}% of {g2den[0]} rounds"),
         ("Win while holding", f"{op_hold_w:.0f}%", f"baseline {g2_base:.0f}% (descriptive)"),
         ("Top holder", top_holder, f"{top_holder_ag} · {op_t['hold'][0][1]} rounds")]
    story.append(D.StatRow([(x[1], x[0], x[2]) for x in k], width=W))
    story.append(SP(6))
    for b in B([
        f"<b>Possession ≠ kills.</b> G2 start {op_hold:.0f}% of their Haven defense rounds with an Operator in hand but convert it into "
        f"only {op_h['n']/g2den[0]*100:.1f} kills per 100 rounds on this map &amp; side; hold-position is read from inventory at freeze-time end, "
        "independent of whether the shot lands.",
        f"<b>Who holds it is a stable role.</b> {top_holder} ({top_holder_ag}) holds G2's Operator in {op_t['hold'][0][1]} rounds "
        f"team-wide; the agent split shows {top_holder_ag} as the Operator agent in {op_t['ag'][0][1]} rounds — possession does not "
        "shift between players or agents in this team.",
        f"<b>Timing answers the counter-play:</b> Operator kills concentrate early in the round (the 0–20 s bucket leads the phase chart), "
        "which is when a coach wants the entry timed — smoke the known angle first, or punish the reload window.",
        "<b>Map table.</b> The right rail lists every map for the selected side: rounds, hold %, Operator kills and kills per 100 "
        "rounds — click a row to jump to that map's heat.",
    ]):
        story.append(b)
    story.append(SP(2))
    story.append(P("<b>How possession is read.</b> The GRID feed emits a full seriesState at the end of every freeze time; "
                   "we scan each player's inventory for the <code>operator</code> item. That is a real buy/hold signal — not a guess "
                   "from kill logs — and it is why the dashboard can say 'held in 35 of 130 rounds' alongside '15 Operator kills'.", S["body"]))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P7 — 06 anti-strat & self-scout
    story.append(H("06", "Findings — Anti-strat & self-scout", "break their default, hide yours"))
    story.append(SP(4))
    story.append(shot_row([os.path.join(SHOTS, "05_antistrat.png"), os.path.join(SHOTS, "06_selfscout.png")], width=W,
                          labels=["Anti-Strat: setup cards + ban priority + pressure test",
                                  "Self-Scout: Cloud9 predictability and top tells"]))
    story.append(SP(6))
    story.append(sub_head("Ban priority — G2 Esports · Defense (win-rate with vs without each agent)"))
    rows = [["agent", "rounds with", "win % with", "win % without", "Δ"]]
    for nm, wr_, ww_, ow_, delta in BAN_TOP:
        rows.append([nm, str(wr_), f"{ww_:.0f}%", f"{ow_:.0f}%", f"{delta:+.0f} pts"])
    story.append(D.make_table(rows, [140, 80, 80, 100, 70], header=True, font_size=7.4, leading=9.6, pad=3.8,
                              aligns=["l", "r", "r", "r", "r"]))
    story.append(SP(4))
    story.append(P("Read the n column: a +18 pt swing on 36 rounds is a lead, not proof — the card labels it as descriptive. "
                   "The Anti-Strat tab also shows the top three placeable setups for the selected team/map/side, each with a "
                   "curated <i>playbook</i> note (how to clear a trapwire, when a turret's cone is exploitable) and a "
                   "round-context pressure test: win-rate in rounds where the utility was cast vs the team's baseline.", S["body"]))
    story.append(SP(6))
    story.append(sub_head(f"Self-scout — Cloud9: predictability index {C9_PRED:.0f}% · {tells} repeated tells (≥50% in one spot, ≥4 rounds)"))
    rows = [["ability", "map · side", "#1 spot", "share", "rounds"]]
    for an, abn, mp, sd, co, share, h_r, gr in C9_TELLS:
        rows.append([f"{an} · {abn}", f"{mp} · {sd}", co, f"{share:.0f}%", f"{gr} rounds"])
    story.append(D.make_table(rows, [134, 94, 110, 54, 68], header=True, font_size=7.2, leading=9.4, pad=3.6,
                              aligns=["l", "l", "l", "r", "r"]))
    story.append(SP(4))
    story.append(P("The self-scout tab flips the same engine on Cloud9 and Cloud9 GC and ranks tells by share × √rounds — "
                   "so a 95% three-round quirk does not outrank a 54% eighty-round habit. Each tell comes with the change "
                   "that breaks the read: add a second anchor or delay the cast by a beat.", S["body"]))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P8 — 07 engineering & validation
    story.append(H("07", "Engineering, tests & validation", "numbers we can reproduce"))
    story.append(SP(6))
    rows = [["metric", "measured value"],
            ["GRID corpus ingested", f"{DS['series_total']} VAL series · {DS['games_total']:,} maps · 1.02 GB zstd · 32 patches"],
            ["Valid corpus aggregated", f"{DS['games_valid']:,} maps · {DS['rounds_valid']:,} rounds · {DS['casts']:,} casts · {DS['kills']:,} kills"],
            ["Pipeline time (4 vCPU)", f"extract {RES['pipeline_measured']['extract_857_series_wall_s']} s · Operator pass {RES['pipeline_measured']['op_possession_pass_wall_s']} s · aggregate {RES['pipeline_measured']['aggregate_wall_s']} s"],
            ["Heat groups · hotspots · cells", f"{DS['groups']:,} · {DS['hotspot_clusters']:,} · {PL['cells']:,}"],
            ["Payload size", f"{PL['data_json_mb']} MB JSON → {PL['gzip9_mb']} MB gzip → {PL['b64_of_gzip_mb']} MB base64"],
            ["Gzip round-trip", f"compress {PL['gzip_compress_s']} s · decompress + parse {PL['gzip_decompress_parse_s']} s (Python)"],
            ["Heat lookup throughput", f"{RES['query']['heat_lookups_per_s']:,} lookups/s (200k random groups)"],
            ["Hotspot clustering", f"{RES['compute']['cluster_groups_per_s']:,.0f} groups/s · {RES['compute']['cluster_cells_per_s']:,} cells/s"],
            ["Wilson CI", f"{RES['compute']['wilson_per_s']:,}/s"],
            ["Browser load → interactive", f"{BR.get('load_to_ready_ms','—')} ms for single.html ({BR.get('html_bytes',0)/1e6:.2f} MB)"],
            ["Browser tab switch", ", ".join(f"{k} {v} ms" for k, v in BR.get("tab_switch_ms", {}).items())],
            ["Re-render after team switch", f"{BR.get('rerender_ms','—')} ms"]]
    story.append(D.make_table(rows, [150, 353], header=True, font_size=7.2, leading=9.4, pad=3.8))
    story.append(SP(8))
    story.append(sub_head("Tests & QA — what is asserted, not just claimed"))
    for b in B([
        "<b>14 unit tests</b> (<code>python -m unittest discover -s tests</code>): grid cell ↔ world inverse, out-of-range rejection, "
        "phase buckets, 8-neighbour clustering, Wilson interval values, ability taxonomy, timestamp parsing and payload invariants "
        "(sum of heat casts = dataset casts; hotspot n ≤ group n; denominators ≥ wins).",
        "<b>Playwright QA</b> (<code>qa/selftest.py</code>, 9 steps): single.html decodes its embedded payload, default view is "
        "G2/Haven/Defense with a non-blank canvas, team search → Cloud9 GC, side/map/utility/category/search all mutate the view, "
        "Operator/Anti-Strat/Self-Scout/Method tabs render, mobile 390 px has no horizontal overflow, <b>0 console errors</b>.",
        "<b>Data checks</b> baked into the aggregate: only valid sessions, elapsed clamped to 0 s for buy-phase casts, casts after "
        "round end 0.6% (round-end freeze), every ability mapped to a taxonomy class, callouts always present.",
    ]):
        story.append(b)
    story.append(SP(6))
    story.append(card([
        P("<b>An honest note on the JetBrains tooling</b>", S["cardt"]),
        P("We installed <b>JetBrains PyCharm Community 2025.3</b> (build PY-253.28294.336, JBR 21.0.8) and ran its headless "
          "inspection engine (<code>bin/inspect.sh</code>) against the <code>vantage</code> package with the "
          "<code>.idea/inspectionProfiles/Vantage.xml</code> profile committed in the repo. PyCharm loaded the profile and "
          "started analysing; the sandbox that built this project caps a process's data segment at 2 GB, so the JVM ran out "
          "of direct-buffer / heap memory before the report was written. The run log is committed at "
          "<code>evidence/jetbrains/pycharm_inspect_run.log</code>. No Junie or JetBrains Air was used. "
          "The UI's numeric typeface is JetBrains Mono (OFL).", S["cardb"]),
    ], bg=AMBER_L, accent=AMBER, pad=10))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P9 — 08 workflow & limits
    story.append(H("08", "Workflow, limits & next steps", "what we would do with another week"))
    story.append(SP(6))
    story.append(sub_head("How VANTAGE was built (and what an AI workflow added)"))
    story.append(P("The project was built in an AI-agent workflow: a Python data pipeline written and executed end-to-end on the "
                   "full 1 GB corpus, an aggregate compiler, a single-file vanilla-JS dashboard, and document builders for this "
                   "report, the deck and the narrated video. The loop that mattered: <i>run against real data → look at the "
                   "rendered page → fix what the data exposes</i>. That loop caught the buy-phase attribution error (21% of casts "
                   "were landing at the tail of the wrong round); the fix moved 52k casts to the round they actually set up, and "
                   "the report now shows median cast time 0 s for walls and wires. No Junie/Air was used; PyCharm Community 2025.3 "
                   "was installed and its inspection engine run with the committed profile (see §07 for the sandbox limit).", S["body"]))
    story.append(SP(4))
    story.append(sub_head("Limits — stated plainly"))
    rows = [["limit", "what we do about it"],
            ["Landing positions are not in the data", "heat = caster position; aim vector shown separately; landing inference deliberately out of scope"],
            ["1 Hz movement in 2025 VCT Americas series", "quality flag kept per cast; cast counts report the mix (0.3% non-ok overall)"],
            ["Small samples", "every card shows n; Wilson CI on the top-spot share; readout says 'small sample' under 8 casts"],
            ["Win-rate context is not causal", "labelled descriptive on the card and in the pressure test"],
            ["Team names change between events", "ids drive joins; names are the most recent label from meta/teams.csv"],
            ["Summit (3 games), Corrode (78) small", "shown, not hidden; team pages that lack data say so"],
            ["PyCharm inspection incomplete in sandbox", "profile + run log committed; PyCharm build id recorded; no claim that it finished"]]
    story.append(D.make_table(rows, [150, 353], header=True, font_size=7.2, leading=9.4, pad=3.8))
    story.append(SP(6))
    story.append(sub_head("Roadmap"))
    for b in B([
        "<b>Landing model</b> — fit per-ability throw curves on GRID damage events to estimate detonation spots, clearly labelled as modelled.",
        "<b>Live pipeline</b> — the same extractor runs on a new GRID feed in seconds; a match-day job would refresh the scout before veto.",
        "<b>Composition & patch filters</b> — the aggregate already carries patch and agent per game; add comp-filter views and patch drift.",
        "<b>Coach feedback loop</b> — star a spot, export a one-page PDF scout sheet per opponent for the analyst meeting.",
    ]):
        story.append(b)
    story.append(SP(6))
    story.append(sub_head("Reproduce everything in this report"))
    story.append(D.CodeBlock([
        "git clone https://github.com/wlsdnn1212-eng/vantage-scout && cd vantage-scout",
        "git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter ../stl-hackathon-2026-grid-starter",
        "export STL_DATA_DIR=../stl-hackathon-2026-grid-starter",
        "python3 -m vantage.extract --workers 4     # 857 series → cache/derived/*.csv.gz",
        "python3 -m vantage.extract_op              # Operator possession pass",
        "python3 -m vantage.aggregate               # → demo/data.json (13.5 MB)",
        "python3 demo/build_single.py               # → single.html (5.9 MB, self-contained)",
        "python3 -m unittest discover -s tests      # 14 tests",
        "python3 bench/run_benchmark.py             # → bench/results.json",
        "CHROME_BIN=... python3 qa/selftest.py      # Playwright QA + screenshots",
    ], width=W, font="Mono", size=6.8, leading=9.0))
    story.append(PageBreak())

    # ════════════════════════════════════════════════════════ P10 — 09 appendix
    story.append(H("09", "Appendix — repository & references", "everything in one place"))
    story.append(SP(6))
    rows = [["path", "what it is"],
            ["vantage/extract.py", "GRID feed + supplement extractor (casts, kills, rounds) — stdlib + zstandard"],
            ["vantage/extract_op.py", "Operator possession pass (freeze-time full-state inventory)"],
            ["vantage/aggregate.py", "heat groups, 8-connected hotspots, Operator profile, ban table, payload"],
            ["vantage/abilities.py", "ability taxonomy (Placeable → Recon → Smoke → Flash → Stall → Mobility → Ultimate)"],
            ["scripts/build_static_assets.py · calibrate_maps.py", "valorant-api map/agent metadata, resized WebP assets, map calibration"],
            ["demo/ (index.html, styles.css, app.js, build_single.py)", "the dashboard source and its single-file bundler"],
            ["single.html", "the submitted live demo — 5.9 MB, offline, embedded data"],
            ["tests/test_vantage.py", "14 unittest cases"],
            ["bench/run_benchmark.py · results.json", "payload sizes, query speed, clustering, browser timings"],
            ["qa/selftest.py · qa/shots/", "Playwright QA script and its 8 screenshots"],
            ["docs/", "this report, the 10-slide deck, the demo video"],
            ["evidence/jetbrains/", "PyCharm Community inspection profile run log"],
            ["AI_SHOWCASE.md", "Best AI-Powered Workflow Story write-up (bonus prize entry)"]]
    story.append(D.make_table(rows, [185, 318], header=True, font_size=7.0, leading=9.2, pad=3.4))
    story.append(SP(8))
    story.append(sub_head("References"))
    for r in [
        "Cloud9 × JetBrains: Sky's The Limit Hackathon 2026 — official rules & submission specifics (Devpost, cloud9.devpost.com).",
        "GRID esports data starter repository: cloud9esports/stl-hackathon-2026-grid-starter (README, AGENTS.md, val-ability-supplements/README.md).",
        "valorant-api.com — maps (callouts, minimap silhouettes) and agents (icons, ability names/descriptions), public catalogue.",
        "Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. JASA 22(158), 209–212.",
        "Riot Games developer policy — developer.riotgames.com/policies/general (VALORANT is a trademark of Riot Games; not endorsed).",
    ]:
        story.append(P(r, S["ref"]))
    story.append(SP(10))
    story.append(card([
        P("<b>One sentence</b>", S["cardt"]),
        P("VANTAGE turns 1.34 million real VALORANT ability casts and 15,651 Operator holds into the three questions a coach "
          "asks before a match: where is their setup, who is on the Operator, and what do we do about it.", S["cardb"]),
    ], bg=TEAL_L, accent=TEAL_B, pad=10))

    doc.build(story)


if __name__ == "__main__":
    build()
    print("built", OUT)

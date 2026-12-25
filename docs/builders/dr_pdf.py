# -*- coding: utf-8 -*-
"""Shared PDF helpers for the Decision Receipt Stage 4 deliverables."""
import math
import os

from reportlab.lib.colors import HexColor, Color, white, black
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Paragraph, Spacer, Table, TableStyle, Flowable,
                                Image as RLImage, KeepTogether)

# ----------------------------------------------------------------------------
# Fonts: Inter (static weights) + Liberation Mono for code
# ----------------------------------------------------------------------------
INTER_DIR = "/workspace/.tools/inter/extras/ttf"
LIB_DIR = "/usr/share/fonts/truetype/liberation"

_FONTS_REGISTERED = False


def register_fonts():
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    pairs = [
        ("Inter", "Inter-Regular.ttf"),
        ("Inter-Md", "Inter-Medium.ttf"),
        ("Inter-Sb", "Inter-SemiBold.ttf"),
        ("Inter-B", "Inter-Bold.ttf"),
        ("Inter-XB", "Inter-ExtraBold.ttf"),
        ("Inter-Blk", "Inter-Black.ttf"),
        ("Inter-I", "Inter-Italic.ttf"),
        ("Inter-MdI", "Inter-MediumItalic.ttf"),
        ("Inter-SbI", "Inter-SemiBoldItalic.ttf"),
        ("Inter-BI", "Inter-BoldItalic.ttf"),
        ("Disp-Blk", "InterDisplay-Black.ttf"),
        ("Disp-XB", "InterDisplay-ExtraBold.ttf"),
        ("Disp-B", "InterDisplay-Bold.ttf"),
        ("Disp-Sb", "InterDisplay-SemiBold.ttf"),
    ]
    for name, fn in pairs:
        path = os.path.join(INTER_DIR, fn)
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont(name, path))
    pdfmetrics.registerFont(TTFont("Mono", os.path.join(LIB_DIR, "LiberationMono-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Mono-B", os.path.join(LIB_DIR, "LiberationMono-Bold.ttf")))
    pdfmetrics.registerFontFamily("Inter", normal="Inter", bold="Inter-B", italic="Inter-I", boldItalic="Inter-BI")
    pdfmetrics.registerFontFamily("Inter-Md", normal="Inter-Md", bold="Inter-B", italic="Inter-MdI", boldItalic="Inter-BI")
    pdfmetrics.registerFontFamily("Inter-Sb", normal="Inter-Sb", bold="Inter-B", italic="Inter-SbI", boldItalic="Inter-BI")
    pdfmetrics.registerFontFamily("Inter-B", normal="Inter-B", bold="Inter-XB", italic="Inter-BI", boldItalic="Inter-BI")
    pdfmetrics.registerFontFamily("Disp-Blk", normal="Disp-Blk", bold="Inter-Blk", italic="Inter-Blk", boldItalic="Inter-Blk")
    _FONTS_REGISTERED = True


# ----------------------------------------------------------------------------
# Palette
# ----------------------------------------------------------------------------
NAVY = HexColor("#0E2238")
NAVY2 = HexColor("#1C3B5A")
NAVY3 = HexColor("#2A4D70")
NAVY_DEEP = HexColor("#0B1B2C")
TEAL = HexColor("#0F7C86")
TEAL_D = HexColor("#0B5F67")
TEAL_B = HexColor("#2BB3A3")
TEAL_L = HexColor("#E7F3F4")
TEAL_M = HexColor("#BFE0E2")
AMBER = HexColor("#D9822B")
AMBER_D = HexColor("#9A5A17")
AMBER_L = HexColor("#FDF2E3")
RED = HexColor("#B3261E")
RED_L = HexColor("#F9E4E1")
GREEN = HexColor("#2E7D5B")
GREEN_L = HexColor("#E2F1E9")
INK = HexColor("#1E2A38")
GRAY = HexColor("#5C6B7E")
GRAY_L = HexColor("#8A98A9")
LGRAY = HexColor("#E1E8EF")
PAPER = HexColor("#F5F8FB")
PAPER2 = HexColor("#ECF2F7")
WHITE = HexColor("#FFFFFF")
COVER_TXT = HexColor("#D8E2EC")
COVER_MUT = HexColor("#8FA2B8")
COVER_BG = HexColor("#0B1B2C")
SOFT_DARK = HexColor("#16324F")

PAGE_W, PAGE_H = A4
W = PAGE_W - 2 * 46  # 503.27


def st(name, **kw):
    base = dict(fontName="Inter", fontSize=9.4, leading=13.6, textColor=INK,
                alignment=TA_LEFT, spaceAfter=0, spaceBefore=0)
    base.update(kw)
    return ParagraphStyle(name, **base)


def styles():
    return dict(
        body=st("body", spaceAfter=7),
        body_last=st("body_last", spaceAfter=0),
        lead=st("lead", fontName="Inter", fontSize=11.6, leading=17, textColor=NAVY2, spaceAfter=8),
        small=st("small", fontSize=8.2, leading=11.6, textColor=GRAY),
        tiny=st("tiny", fontSize=7.2, leading=9.9, textColor=GRAY),
        cap=st("cap", fontName="Inter-I", fontSize=7.4, leading=10, textColor=GRAY_L, spaceBefore=3),
        bul=st("bul", fontSize=8.9, leading=12.7, leftIndent=10, bulletIndent=0, spaceAfter=3.2),
        td=st("td", fontSize=7.9, leading=10.7, textColor=INK),
        tdb=st("tdb", fontName="Inter-Sb", fontSize=7.9, leading=10.7, textColor=NAVY),
        tds=st("tds", fontSize=7.4, leading=10.0, textColor=INK),
        th=st("th", fontName="Inter-Sb", fontSize=7.1, leading=9.2, textColor=WHITE),
        thd=st("thd", fontName="Inter-B", fontSize=8.2, leading=10.8, textColor=NAVY),
        cardt=st("cardt", fontName="Inter-B", fontSize=9.6, leading=12.4, textColor=NAVY, spaceAfter=3),
        cardb=st("cardb", fontSize=8.1, leading=11.4, textColor=INK, spaceAfter=2),
        h3=st("h3", fontName="Inter-B", fontSize=12.5, leading=15.5, textColor=NAVY, spaceBefore=4, spaceAfter=5),
        quote=st("quote", fontName="Inter-MdI", fontSize=12.4, leading=17.6, textColor=NAVY2),
        ref=st("ref", fontSize=7.6, leading=10.6, textColor=GRAY, leftIndent=12, firstLineIndent=-12, spaceAfter=2.5),
        code=st("code", fontName="Mono", fontSize=7.3, leading=9.6, textColor=HexColor("#CFE0EE")),
    )


def P(text, style):
    return Paragraph(text, style)


def bullets(items, style):
    return [Paragraph(t, style, bulletText="•") for t in items]


# ----------------------------------------------------------------------------
# Drawing helpers
# ----------------------------------------------------------------------------
def draw_wrapped(c, x, y_top, maxw, text, font, size, leading, color, align="left", max_lines=None):
    words = text.split()
    lines, cur = [], ""
    for wd in words:
        t = wd if not cur else cur + " " + wd
        if pdfmetrics.stringWidth(t, font, size) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if max_lines:
        lines = lines[:max_lines]
    c.setFont(font, size)
    c.setFillColor(color)
    y = y_top - size * 0.86
    for ln in lines:
        if align == "center":
            c.drawCentredString(x + maxw / 2.0, y, ln)
        elif align == "right":
            c.drawRightString(x + maxw, y, ln)
        else:
            c.drawString(x, y, ln)
        y -= leading
    return y


def arrow(c, x1, y1, x2, y2, color, width=1.1, head=4.5):
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(width)
    c.line(x1, y1, x2, y2)
    ang = math.atan2(y2 - y1, x2 - x1)
    a1 = ang + math.radians(150)
    a2 = ang - math.radians(150)
    p = c.beginPath()
    p.moveTo(x2, y2)
    p.lineTo(x2 + head * math.cos(a1), y2 + head * math.sin(a1))
    p.lineTo(x2 + head * math.cos(a2), y2 + head * math.sin(a2))
    p.close()
    c.drawPath(p, fill=1, stroke=0)


def pill(c, x, y, w, h, fill, text, tcolor, font="Inter-Sb", size=6.8, radius=None):
    c.setFillColor(fill)
    c.roundRect(x, y, w, h, radius if radius is not None else h / 2.0, fill=1, stroke=0)
    c.setFillColor(tcolor)
    c.setFont(font, size)
    c.drawCentredString(x + w / 2.0, y + (h - size * 0.72) / 2.0 + 0.3, text)


# ----------------------------------------------------------------------------
# Flowables
# ----------------------------------------------------------------------------
class SectionHead(Flowable):
    """Numbered section header with a hairline."""

    def __init__(self, num, title, right=None, width=W):
        Flowable.__init__(self)
        self.num, self.title, self.right, self.width = num, title, right, width
        self.height = 32

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(TEAL)
        c.roundRect(0, self.height - 23, 30, 22, 4, fill=1, stroke=0)
        c.setFillColor(WHITE)
        c.setFont("Inter-B", 10.2)
        c.drawCentredString(15, self.height - 16.6, self.num)
        c.setFillColor(NAVY)
        size = 18.5
        right_txt = self.right.upper() if self.right else None
        avail = self.width - 40
        if right_txt:
            rw = pdfmetrics.stringWidth(right_txt, "Inter-Sb", 6.9) + 16
            avail = self.width - 40 - rw
        sw = pdfmetrics.stringWidth(self.title, "Disp-B", size)
        if sw > avail:
            size = max(13.0, size * avail / sw)
            sw = pdfmetrics.stringWidth(self.title, "Disp-B", size)
            if right_txt and sw > avail:
                right_txt = None
        c.setFont("Disp-B", size)
        baseline = self.height - 17.6 + (18.5 - size) * 0.42
        c.drawString(40, baseline, self.title)
        if right_txt:
            c.setFillColor(GRAY_L)
            c.setFont("Inter-Sb", 6.9)
            c.drawRightString(self.width, self.height - 15.0, right_txt)
        c.setStrokeColor(LGRAY)
        c.setLineWidth(0.8)
        c.line(0, 1.5, self.width, 1.5)


class Rule(Flowable):
    def __init__(self, width=W, color=LGRAY, thick=0.7, space_before=0, space_after=0):
        Flowable.__init__(self)
        self.width, self.color, self.thick = width, color, thick
        self.height = thick + space_before + space_after
        self.sb, self.sa = space_before, space_after

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setStrokeColor(self.color)
        c.setLineWidth(self.thick)
        c.line(0, self.sa, self.width, self.sa)


class Card(Flowable):
    """Rounded card wrapping a list of flowables."""

    def __init__(self, inner, width, bg=PAPER, border=None, pad=10, accent=None, radius=6, accent_w=2.6):
        Flowable.__init__(self)
        self.inner = inner
        self.width = width
        self.bg, self.border, self.pad, self.accent, self.radius = bg, border, pad, accent, radius
        self.accent_w = accent_w
        self._hs = None

    def wrap(self, aw, ah):
        if aw and aw > 1 and aw < self.width:
            self.width = aw
        iw = self.width - 2 * self.pad
        hs = []
        for f in self.inner:
            w_, h_ = f.wrap(iw, ah)
            hs.append(h_)
        self._hs = hs
        self.height = sum(hs) + 2 * self.pad
        return self.width, self.height

    def draw(self):
        c = self.canv
        if self.bg is not None:
            c.setFillColor(self.bg)
            c.roundRect(0, 0, self.width, self.height, self.radius, fill=1, stroke=0)
        if self.border is not None:
            c.setStrokeColor(self.border)
            c.setLineWidth(0.7)
            c.roundRect(0, 0, self.width, self.height, self.radius, fill=0, stroke=1)
        if self.accent is not None:
            c.setFillColor(self.accent)
            # left accent bar
            c.rect(0, 2, self.accent_w, self.height - 4, fill=1, stroke=0)
        y = self.height - self.pad
        iw = self.width - 2 * self.pad
        for f, h_ in zip(self.inner, self._hs):
            f.wrap(iw, 10000)
            f.drawOn(c, self.pad, y - h_)
            y -= h_


class Stat(Flowable):
    """Compact KPI cell."""

    def __init__(self, value, label, sub=None, width=118, dark=False, accent=TEAL_B, vsize=15.5):
        Flowable.__init__(self)
        self.value, self.label, self.sub = value, label, sub
        self.width, self.dark, self.accent, self.vsize = width, dark, accent, vsize
        self.height = (17 + 10 + (11 if sub else 0)) + 6

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(self.accent)
        c.roundRect(0, self.height - 3, 26, 3, 1.5, fill=1, stroke=0)
        c.setFillColor(WHITE if self.dark else NAVY)
        c.setFont("Display-B" if False else "Disp-B", self.vsize)
        c.drawString(0, self.height - 22, self.value)
        c.setFillColor(COVER_MUT if self.dark else GRAY)
        c.setFont("Inter-Md", 7.4)
        c.drawString(0, self.height - 34, self.label)
        if self.sub:
            c.setFillColor(COVER_MUT if self.dark else GRAY_L)
            c.setFont("Inter", 6.6)
            c.drawString(0, self.height - 44, self.sub)


class StatRow(Flowable):
    def __init__(self, items, width=W, dark=False, accent=TEAL_B):
        Flowable.__init__(self)
        self.items = items  # list of (value, label, sub)
        self.width, self.dark, self.accent = width, dark, accent
        self.vsize = 15.5
        self.cell_h = 52

    def wrap(self, aw, ah):
        return self.width, self.cell_h + 8

    def draw(self):
        c = self.canv
        n = len(self.items)
        gap = 8
        cw = (self.width - gap * (n - 1)) / n
        for i, (val, lab, sub) in enumerate(self.items):
            x = i * (cw + gap)
            h = self.cell_h
            c.setFillColor(HexColor("#16324F") if self.dark else WHITE)
            c.setStrokeColor(HexColor("#23415F") if self.dark else LGRAY)
            c.setLineWidth(0.7)
            c.roundRect(x, 0, cw, h, 6, fill=1, stroke=1)
            c.setFillColor(self.accent)
            c.roundRect(x, h - 4, 24, 3, 1.5, fill=1, stroke=0)
            c.setFillColor(WHITE if self.dark else NAVY)
            c.setFont("Disp-B", self.vsize)
            c.drawString(x + 10, h - 22, val)
            c.setFillColor(COVER_MUT if self.dark else GRAY)
            c.setFont("Inter-Md", 7.2)
            c.drawString(x + 10, h - 34, lab)
            if sub:
                c.setFillColor(COVER_MUT if self.dark else GRAY_L)
                c.setFont("Inter", 6.4)
                c.drawString(x + 10, h - 45, sub)


class CodeBlock(Flowable):
    """Dark monospace code block drawn line by line (no paragraph escaping headaches)."""

    def __init__(self, lines, width=W, pad=9, font="Mono", size=7.3, leading=9.7,
                 bg=HexColor("#0F2236"), fg=HexColor("#CFE0EE"), radius=6):
        Flowable.__init__(self)
        self.lines = lines
        self.width, self.pad, self.font, self.size, self.leading = width, pad, font, size, leading
        self.bg, self.fg, self.radius = bg, fg, radius
        self.height = len(lines) * leading + 2 * pad

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(self.bg)
        c.roundRect(0, 0, self.width, self.height, self.radius, fill=1, stroke=0)
        c.setFillColor(self.fg)
        c.setFont(self.font, self.size)
        y = self.height - self.pad - self.size * 0.9
        for ln in self.lines:
            c.drawString(self.pad, y, ln)
            y -= self.leading


def img(path, width, max_h=None):
    im = RLImage(path)
    iw, ih = im.imageWidth, im.imageHeight
    h = width * ih / iw
    if max_h and h > max_h:
        h = max_h
        width = h * iw / ih
    im.drawWidth, im.drawHeight = width, h
    return im


def fit_img(path, box_w, box_h):
    """Scale to fit inside box; returns RLImage."""
    im = RLImage(path)
    iw, ih = im.imageWidth, im.imageHeight
    s = min(box_w / iw, box_h / ih)
    im.drawWidth, im.drawHeight = iw * s, ih * s
    return im


def make_table(rows, col_widths, header=True, header_bg=NAVY, header_fg=WHITE, zebra=True,
               font_size=7.9, leading=10.7, pad=5.0, grid=True, valign="TOP",
               aligns=None, first_col_bold=False, row_bgs=None, line_color=LGRAY):
    """rows: list of lists of str (may contain Paragraph markup)."""
    data = []
    for r_i, row in enumerate(rows):
        out = []
        for c_i, cell in enumerate(row):
            if isinstance(cell, str):
                if header and r_i == 0:
                    sty = ParagraphStyle("th_%d_%d" % (r_i, c_i), fontName="Inter-Sb", fontSize=font_size - 0.5,
                                         leading=leading - 0.8, textColor=header_fg, alignment=TA_LEFT)
                    out.append(Paragraph(cell, sty))
                else:
                    fn = "Inter-Sb" if (first_col_bold and c_i == 0) else "Inter"
                    al = TA_LEFT
                    if aligns and aligns[c_i] == "r":
                        al = TA_RIGHT
                    elif aligns and aligns[c_i] == "c":
                        al = TA_CENTER
                    sty = ParagraphStyle("td_%d_%d" % (r_i, c_i), fontName=fn, fontSize=font_size, leading=leading,
                                         textColor=INK, alignment=al)
                    out.append(Paragraph(cell, sty))
            else:
                out.append(cell)
        data.append(out)
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), valign),
        ("LEFTPADDING", (0, 0), (-1, -1), pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad * 0.75),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad * 0.75 + 1),
    ]
    if header:
        cmds.append(("BACKGROUND", (0, 0), (-1, 0), header_bg))
    if zebra:
        for r in range(1 if header else 0, len(rows)):
            if (r % 2 == 0):
                cmds.append(("BACKGROUND", (0, r), (-1, r), HexColor("#F3F7FB")))
    if row_bgs:
        for r, col in row_bgs.items():
            cmds.append(("BACKGROUND", (0, r), (-1, r), col))
    if grid:
        cmds += [("LINEBELOW", (0, 0), (-1, -1), 0.5, line_color)]
    t.setStyle(TableStyle(cmds))
    return t


def crop_bottom(src, dst, keep_frac):
    """Write a copy of the image keeping the top `keep_frac` of its height (for clean crops)."""
    from PIL import Image
    im = Image.open(src)
    w, h = im.size
    im.crop((0, 0, w, int(h * keep_frac))).save(dst)
    return dst


def crop_region(src, dst, left, top, right, bottom):
    from PIL import Image
    im = Image.open(src)
    w, h = im.size
    im.crop((int(w * left), int(h * top), int(w * right), int(h * bottom))).save(dst)
    return dst

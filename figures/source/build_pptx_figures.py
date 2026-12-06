#!/usr/bin/env python3
"""Build the four native editable PPTX figures for the manuscript and supplement.

Figures built (100% native PowerPoint shapes, connectors, and Times New Roman text):
  - fig01_road_scenario.pptx      (468 x 148 pt)
  - fig02_context_auditing.pptx   (468 x 150 pt)
  - fig04_extremal_witnesses.pptx (468 x 150 pt)
  - sf01_guards_sharing.pptx      (468 x 152 pt)
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Iterable, Sequence, Tuple

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

OUT_DIR = Path(os.environ.get("FIG_OUT_DIR", str(Path(__file__).resolve().parent.parent / "assets"))).resolve()
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Unified AMC semantic palette (shared verbatim with build_data_figures.py)
INK = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x74, 0x7A, 0x80)
GRID = RGBColor(0xDC, 0xE0, 0xE3)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

DAG = RGBColor(0x28, 0x57, 0x82)
DAG_FILL = RGBColor(0xEE, 0xF4, 0xF9)

TTSP = RGBColor(0x16, 0x74, 0x6C)
TTSP_FILL = RGBColor(0xEC, 0xF5, 0xF4)

SHARED = RGBColor(0x71, 0x52, 0x8D)
SHARED_FILL = RGBColor(0xF3, 0xEF, 0xF7)

OBS = RGBColor(0xAB, 0x54, 0x25)
OBS_FILL = RGBColor(0xFC, 0xF3, 0xED)

SOFT_GRAY = RGBColor(0xF7, 0xF8, 0xF9)
FONT_NAME = "Times New Roman"


def clear_shadow(shape) -> None:
    spPr = shape._element.spPr
    for eff in spPr.findall(qn("a:effectLst")):
        spPr.remove(eff)
    spPr.append(etree.Element(qn("a:effectLst")))
    style = shape._element.find(qn("p:style"))
    if style is not None:
        for ref in style.findall(qn("a:effectRef")):
            ref.set("idx", "0")


def set_dash(shape, dash: str | None) -> None:
    if not dash:
        return
    ln = shape._element.spPr.find(qn("a:ln"))
    if ln is None:
        ln = etree.SubElement(shape._element.spPr, qn("a:ln"))
    for child in ln.findall(qn("a:prstDash")):
        ln.remove(child)
    prst = etree.SubElement(ln, qn("a:prstDash"))
    prst.set("val", dash)


def set_arrow(shape, tail: bool = True, head: bool = False, size: str = "sm") -> None:
    ln = shape._element.spPr.find(qn("a:ln"))
    if ln is None:
        ln = etree.SubElement(shape._element.spPr, qn("a:ln"))
    for tag in ("a:headEnd", "a:tailEnd"):
        for c in ln.findall(qn(tag)):
            ln.remove(c)
    if head:
        he = etree.SubElement(ln, qn("a:headEnd"))
        he.set("type", "triangle")
        he.set("w", size)
        he.set("len", size)
    if tail:
        te = etree.SubElement(ln, qn("a:tailEnd"))
        te.set("type", "triangle")
        te.set("w", size)
        te.set("len", size)


def new_slide(width_pt: float, height_pt: float):
    prs = Presentation()
    prs.slide_width = Pt(width_pt)
    prs.slide_height = Pt(height_pt)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = WHITE
    return prs, slide


def add_line(
    slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: RGBColor = INK,
    width: float = 0.9,
    dash: str | None = None,
    arrow: bool = False,
    arrow_size: str = "sm",
):
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2)
    )
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    clear_shadow(conn)
    set_dash(conn, dash)
    if arrow:
        set_arrow(conn, tail=True, head=False, size=arrow_size)
    return conn


def add_edge(
    slide,
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    r1: float = 3.2,
    r2: float = 3.2,
    color: RGBColor = MUTED,
    width: float = 0.9,
    dash: str | None = None,
    arrow: bool = True,
    arrow_size: str = "sm",
    obs_tick: bool = False,
    deleted: bool = False,
    tick_t: float = 0.5,
):
    """Draw a directed graph edge trimmed cleanly to node radii, with optional sensor tick."""
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return None
    ux, uy = dx / dist, dy / dist
    sx, sy = x1 + ux * r1, y1 + uy * r1
    ex, ey = x2 - ux * (r2 + (0.6 if arrow else 0.0)), y2 - uy * (r2 + (0.6 if arrow else 0.0))
    conn = add_line(slide, sx, sy, ex, ey, color=color, width=width, dash=dash, arrow=arrow, arrow_size=arrow_size)

    if obs_tick:
        # Short perpendicular burnt-orange sensor tick at parameter tick_t along trimmed edge
        mx, my = sx + (ex - sx) * tick_t, sy + (ey - sy) * tick_t
        px, py = -uy * 3.0, ux * 3.0
        add_line(slide, mx - px, my - py, mx + px, my + py, color=OBS, width=1.4, arrow=False)
        if deleted:
            # Diagonal deletion slash crossing the sensor tick
            add_line(slide, mx - 3.2, my + 3.2, mx + 3.2, my - 3.2, color=OBS, width=1.2, arrow=False)
    return conn


def add_node(
    slide,
    cx: float,
    cy: float,
    radius: float = 3.2,
    fill: RGBColor = WHITE,
    border: RGBColor = INK,
    border_width: float = 0.9,
    label: str = "",
    label_size: float = 7.5,
    label_color: RGBColor = INK,
    label_bold: bool = False,
):
    ov = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, Pt(cx - radius), Pt(cy - radius), Pt(2 * radius), Pt(2 * radius)
    )
    ov.fill.solid()
    ov.fill.fore_color.rgb = fill
    ov.line.color.rgb = border
    ov.line.width = Pt(border_width)
    clear_shadow(ov)
    if label:
        tf = ov.text_frame
        tf.word_wrap = False
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = label
        r.font.name = FONT_NAME
        r.font.size = Pt(label_size)
        r.font.bold = label_bold
        r.font.color.rgb = label_color
    return ov


def add_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor | None = WHITE,
    border: RGBColor | None = INK,
    border_width: float = 0.85,
    dash: str | None = None,
    rounded: bool = True,
    radius_adj: float = 0.08,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, Pt(x), Pt(y), Pt(w), Pt(h))
    if rounded and len(sh.adjustments) > 0:
        sh.adjustments[0] = radius_adj
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if border is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_width)
        set_dash(sh, dash)
    clear_shadow(sh)
    return sh


def add_rich_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    lines: Sequence[Sequence[Tuple[str, dict]]],
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    default_size: float = 8.2,
    default_color: RGBColor = INK,
    line_spacing: float = 1.08,
):
    """Add an editable textbox with styled runs (italic, bold, color, sub/sup)."""
    tb = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    clear_shadow(tb)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0.5)
    tf.vertical_anchor = valign

    for idx, segs in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        for text, style in segs:
            run = p.add_run()
            run.text = text
            run.font.name = FONT_NAME
            run.font.size = Pt(style.get("size", default_size))
            run.font.bold = bool(style.get("bold", False))
            run.font.italic = bool(style.get("italic", False))
            run.font.color.rgb = style.get("color", default_color)
            if "sub" in style and style["sub"]:
                run._r.get_or_add_rPr().set("baseline", "-15000")
            elif "sup" in style and style["sup"]:
                run._r.get_or_add_rPr().set("baseline", "22000")
    return tb


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float = 8.2,
    color: RGBColor = INK,
    bold: bool = False,
    italic: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
):
    return add_rich_text(
        slide,
        x,
        y,
        w,
        h,
        [[(text, {"size": size, "color": color, "bold": bold, "italic": italic})]],
        align=align,
        valign=valign,
        default_size=size,
        default_color=color,
    )


def add_panel_label(slide, x: float, y: float, letter: str, title: str, accent: RGBColor = INK, w: float = 160.0):
    add_rich_text(
        slide,
        x,
        y,
        w,
        14,
        [[(f"({letter}) ", {"bold": True, "size": 9.0, "color": accent}),
          (title, {"bold": True, "size": 8.6, "color": INK})]],
    )


# =============================================================================
# FIG 1: Road-network deletion ambiguity scenario (468 x 148 pt)
# Top compact legend + 3 panels + dividers
# =============================================================================
def build_fig01() -> Path:
    prs, slide = new_slide(468, 148)

    # Top compact horizontal symbol key (anchored to nsdi26-053_fig1 top legend)
    ky = 8.0
    add_line(slide, 12, ky, 30, ky, color=INK, width=1.0, arrow=True, arrow_size="sm")
    add_line(slide, 20, ky - 2.8, 20, ky + 2.8, color=OBS, width=1.4)
    add_text(slide, 34, ky - 5.5, 92, 12, "Observed link (sensor)", size=7.8, color=INK)

    add_line(slide, 132, ky, 150, ky, color=MUTED, width=0.95, dash="dash", arrow=True, arrow_size="sm")
    add_text(slide, 154, ky - 5.5, 86, 12, "Unobserved / silent", size=7.8, color=INK)

    add_line(slide, 246, ky, 264, ky, color=DAG, width=1.1, dash="sysDot", arrow=True, arrow_size="sm")
    add_text(slide, 268, ky - 5.5, 76, 12, "Express bypass", size=7.8, color=INK)

    add_line(slide, 352, ky, 370, ky, color=INK, width=1.0, arrow=True, arrow_size="sm")
    add_line(slide, 360, ky - 2.8, 360, ky + 2.8, color=OBS, width=1.4)
    add_line(slide, 357, ky + 3.0, 363, ky - 3.0, color=OBS, width=1.2)
    add_text(slide, 374, ky - 5.5, 88, 12, "Dropped detection", size=7.8, color=INK)

    add_line(slide, 6, 18, 462, 18, color=GRID, width=0.65)

    # Subtle vertical panel dividers (27% | 39% | 34%)
    add_line(slide, 128, 23, 128, 143, color=GRID, width=0.65)
    add_line(slide, 310, 23, 310, 143, color=GRID, width=0.65)

    # --- Panel (a): G1 Arterial Grid (x: 6..124) ---
    add_panel_label(slide, 6, 22, "a", "G1 arterial grid", accent=DAG, w=120)
    gx = [20, 50, 80, 110]
    gy = [118, 86, 54]  # bottom to top (North = up, East = right)
    grid_pts = {(i, j): (gx[i], gy[j]) for i in range(4) for j in range(3)}

    obs_grid_edges = {
        ((0, 0), (1, 0)),
        ((0, 1), (0, 2)),
        ((1, 1), (2, 1)),
        ((1, 2), (2, 2)),
        ((0, 1), (1, 1)),
        ((2, 2), (3, 2)),
        ((2, 0), (3, 0)),
    }
    # East edges
    for j in range(3):
        for i in range(3):
            u, v = (i, j), (i + 1, j)
            is_obs = (u, v) in obs_grid_edges
            add_edge(
                slide, grid_pts[u], grid_pts[v], r1=3.2, r2=3.2,
                color=INK if is_obs else MUTED,
                width=0.95 if is_obs else 0.75,
                dash=None if is_obs else "dash",
                obs_tick=is_obs,
            )
    # North edges
    for i in range(4):
        for j in range(2):
            u, v = (i, j), (i, j + 1)
            is_obs = (u, v) in obs_grid_edges
            add_edge(
                slide, grid_pts[u], grid_pts[v], r1=3.2, r2=3.2,
                color=INK if is_obs else MUTED,
                width=0.95 if is_obs else 0.75,
                dash=None if is_obs else "dash",
                obs_tick=is_obs,
            )
    # Single-cell northeast express bypasses (matching exact G1 generator rule)
    add_edge(
        slide, grid_pts[(0, 0)], grid_pts[(1, 1)], r1=3.4, r2=3.4,
        color=DAG, width=1.05, dash="sysDot",
    )
    add_edge(
        slide, grid_pts[(2, 1)], grid_pts[(3, 2)], r1=3.4, r2=3.4,
        color=DAG, width=1.05, dash="sysDot",
    )

    for (i, j), (px, py) in grid_pts.items():
        if (i, j) in ((0, 0), (3, 2)):
            add_node(slide, px, py, radius=3.5, fill=DAG, border=DAG, border_width=0.9)
        else:
            add_node(slide, px, py, radius=2.7, fill=WHITE, border=INK, border_width=0.8)

    add_rich_text(slide, 8, 114, 14, 12, [[("s", {"italic": True, "bold": True, "size": 8.5, "color": DAG})]])
    add_rich_text(slide, 115, 47, 14, 12, [[("t", {"italic": True, "bold": True, "size": 8.5, "color": DAG})]])
    add_text(slide, 8, 129, 118, 15, "East/North arcs + bypasses", size=7.6, color=MUTED)

    # --- Panel (b): Computable SP Corridor Example P(U, S(O_alpha, Z_3)) (x: 134..306) ---
    add_rich_text(
        slide, 134, 22, 174, 14,
        [[("(b) ", {"bold": True, "size": 9.0, "color": TTSP}),
          ("SP example  ", {"bold": True, "size": 8.6, "color": INK}),
          ("P", {"italic": True, "bold": True, "size": 8.6, "color": INK}),
          ("(", {"bold": True, "size": 8.6, "color": INK}),
          ("U", {"italic": True, "bold": True, "size": 8.6, "color": INK}),
          (", ", {"bold": True, "size": 8.6, "color": INK}),
          ("S", {"italic": True, "bold": True, "size": 8.6, "color": INK}),
          ("(", {"bold": True, "size": 8.6, "color": INK}),
          ("O", {"italic": True, "bold": True, "size": 8.6, "color": INK}),
          (", ", {"bold": True, "size": 8.6, "color": INK}),
          ("Z", {"italic": True, "bold": True, "size": 8.6, "color": INK}),
          ("3", {"sub": True, "bold": True, "size": 8.6, "color": INK}),
          ("))", {"bold": True, "size": 8.6, "color": INK})]],
    )

    p_s = (149.0, 86.0)
    p_u = (196.0, 68.0)
    p_m1 = (242.0, 46.0)
    p_m2 = (242.0, 68.0)
    p_m3 = (242.0, 90.0)
    p_t = (292.0, 86.0)
    p_ub = (220.0, 113.0)  # direct silent bypass midpoint bend (represented via two segments? Wait: U is a single direct edge! Draw straight or gentle 1-edge line!)

    # Direct silent bypass U: straight single arc s -> t (bottom track, actually let's place s and t at y=98 so U is a clean straight horizontal edge at y=98 and upper track rises to y=68!)
    p_s = (148.0, 102.0)
    p_u = (194.0, 68.0)
    p_m1 = (242.0, 46.0)
    p_m2 = (242.0, 68.0)
    p_m3 = (242.0, 90.0)
    p_t = (293.0, 102.0)

    # Silent direct bypass U (s -> t)
    add_edge(slide, p_s, p_t, r1=3.8, r2=3.8, color=TTSP, width=1.1, dash="dash")
    # Observed edge alpha (s -> u) with burnt-orange tick and deletion slash
    add_edge(slide, p_s, p_u, r1=3.8, r2=3.4, color=INK, width=1.25, obs_tick=True, deleted=True)
    # Three explicitly expanded simple silent continuations Z_3: u -> m_k -> t
    for pm in (p_m1, p_m2, p_m3):
        add_edge(slide, p_u, pm, r1=3.4, r2=2.8, color=MUTED, width=0.9, dash="dash")
        add_edge(slide, pm, p_t, r1=2.8, r2=3.8, color=MUTED, width=0.9, dash="dash")

    # Nodes
    add_node(slide, *p_s, radius=3.8, fill=TTSP, border=TTSP, border_width=0.9)
    add_node(slide, *p_t, radius=3.8, fill=TTSP, border=TTSP, border_width=0.9)
    add_node(slide, *p_u, radius=3.2, fill=WHITE, border=INK, border_width=0.9)
    for pm in (p_m1, p_m2, p_m3):
        add_node(slide, *pm, radius=2.6, fill=WHITE, border=MUTED, border_width=0.8)

    # Labels in (b)
    add_rich_text(slide, 136, 97, 12, 12, [[("s", {"italic": True, "bold": True, "size": 8.6, "color": TTSP})]])
    add_rich_text(slide, 298, 97, 12, 12, [[("t", {"italic": True, "bold": True, "size": 8.6, "color": TTSP})]])
    add_rich_text(slide, 189, 53, 14, 11, [[("u", {"italic": True, "size": 8.2, "color": INK})]])
    add_rich_text(slide, 155, 67, 26, 12, [[("α", {"italic": True, "bold": True, "size": 8.8, "color": OBS})]])
    add_text(slide, 224, 34, 62, 12, "3 silent paths", size=7.6, color=MUTED)
    add_rich_text(slide, 195, 105, 86, 12, [
        [("silent bypass ", {"size": 7.6, "color": TTSP}),
         ("U", {"italic": True, "size": 7.6, "color": TTSP})]
    ])
    add_rich_text(slide, 134, 121, 174, 24, [
        [("ε", {"italic": True, "bold": True, "size": 8.0, "color": DAG}),
         (" : (", {"size": 7.8}), ("1, 3", {"size": 7.8}), (")  →  ", {"size": 7.8}),
         ("x", {"italic": True, "size": 7.8}), (" + 3", {"size": 7.8}),
         ("    ", {"size": 7.8}),
         ("α", {"italic": True, "bold": True, "size": 8.0, "color": OBS}),
         (" : (", {"size": 7.8}), ("3, 0", {"size": 7.8}), (")  →  3", {"size": 7.8}),
         ("x", {"italic": True, "size": 7.8})]
    ])
    add_text(slide, 134, 134, 174, 12, "Dropping α turns trace α into record ε.", size=7.5, color=MUTED)

    # --- Panel (c): Response score crossover (x: 316..464) ---
    add_panel_label(slide, 316, 22, "c", "Response crossover", accent=OBS, w=146)

    # Coordinate frame: x in [1, 3] -> px [344, 446]; y in [2, 9.5] -> py [120, 42]
    ax_x0, ax_x1 = 344.0, 446.0
    ax_y0, ax_y1 = 120.0, 42.0

    def map_pt(xv: float, yv: float) -> Tuple[float, float]:
        px = ax_x0 + (xv - 1.0) / 2.0 * (ax_x1 - ax_x0)
        py = ax_y0 - (yv - 2.0) / 7.5 * (ax_y0 - ax_y1)
        return (px, py)

    # Light horizontal gridlines at y = 3, 5, 7, 9
    for yv in (3.0, 5.0, 7.0, 9.0):
        _, py = map_pt(1.0, yv)
        add_line(slide, ax_x0, py, ax_x1, py, color=GRID, width=0.55, dash="sysDot")
        add_text(slide, 324, py - 5.2, 17, 11, f"{int(yv)}", size=7.6, color=MUTED, align=PP_ALIGN.RIGHT)

    # Axes
    add_line(slide, ax_x0, ax_y0, ax_x1 + 8, ax_y0, color=INK, width=0.9, arrow=True, arrow_size="sm")
    add_line(slide, ax_x0, ax_y0, ax_x0, ax_y1 - 6, color=INK, width=0.9, arrow=True, arrow_size="sm")

    # x ticks at 1, 1.5, 2, 3
    for xv, lbl in [(1.0, "1"), (1.5, "3/2"), (2.0, "2"), (3.0, "3")]:
        px, _ = map_pt(xv, 2.0)
        add_line(slide, px, ax_y0, px, ax_y0 + 2.8, color=INK, width=0.8)
        add_text(slide, px - 10, ax_y0 + 3.0, 20, 11, lbl, size=7.6, color=INK if xv != 1.5 else OBS, bold=(xv == 1.5), align=PP_ALIGN.CENTER)

    add_rich_text(slide, ax_x1 + 9, ax_y0 - 5.5, 12, 11, [[("x", {"italic": True, "size": 8.4, "color": INK})]])
    add_rich_text(slide, 316, 33, 30, 12, [
        [("f", {"italic": True, "size": 8.2, "color": INK}),
         ("T", {"italic": True, "sub": True, "size": 8.2, "color": INK}),
         ("(", {"size": 8.2}), ("x", {"italic": True, "size": 8.2}), (")", {"size": 8.2})]
    ])

    # Lines: eps = x + 3 (1,4)->(3,6) ; alpha = 3x (1,3)->(3,9)
    p_e1, p_ec, p_e3 = map_pt(1.0, 4.0), map_pt(1.5, 4.5), map_pt(3.0, 6.0)
    p_a1, p_ac, p_a3 = map_pt(1.0, 3.0), map_pt(1.5, 4.5), map_pt(3.0, 9.0)

    # Inactive sub-segments (thin dashed)
    add_line(slide, *p_a1, *p_ac, color=OBS, width=0.95, dash="dash")
    add_line(slide, *p_ec, *p_e3, color=DAG, width=0.95, dash="dash")
    # Active upper envelope f_T(x) (bold solid)
    add_line(slide, *p_e1, *p_ec, color=DAG, width=2.0)
    add_line(slide, *p_ac, *p_a3, color=OBS, width=2.0)

    # Vertical hairline from crossover to x=3/2
    add_line(slide, p_ec[0], p_ec[1] + 3, p_ec[0], ax_y0, color=MUTED, width=0.6, dash="sysDot")

    # Markers
    add_node(slide, *p_e1, radius=2.6, fill=WHITE, border=DAG, border_width=1.0)
    add_node(slide, *p_e3, radius=2.6, fill=WHITE, border=DAG, border_width=1.0)
    add_node(slide, *p_a1, radius=2.6, fill=WHITE, border=OBS, border_width=1.0)
    add_node(slide, *p_a3, radius=2.6, fill=WHITE, border=OBS, border_width=1.0)
    add_node(slide, *p_ec, radius=3.2, fill=INK, border=INK, border_width=0.8)

    # Direct labels
    add_rich_text(slide, 412, 41, 48, 12, [
        [("α", {"italic": True, "bold": True, "size": 8.2, "color": OBS}),
         (": 3", {"size": 8.0, "color": OBS}), ("x", {"italic": True, "size": 8.0, "color": OBS})]
    ])
    add_rich_text(slide, 410, 86, 46, 12, [
        [("ε", {"italic": True, "bold": True, "size": 8.2, "color": DAG}),
         (": ", {"size": 8.0, "color": DAG}), ("x", {"italic": True, "size": 8.0, "color": DAG}),
         (" + 3", {"size": 8.0, "color": DAG})]
    ])
    add_text(slide, 353, 66, 46, 12, "(3/2, 9/2)", size=7.8, bold=True, color=INK)
    add_line(slide, 372, 79, p_ec[0] + 2, p_ec[1] - 3, color=MUTED, width=0.65)
    add_text(slide, 344, 134, 118, 12, "Bold line: upper envelope max", size=7.5, color=MUTED)

    out = OUT_DIR / "fig01_road_scenario.pptx"
    prs.save(out)
    return out


# =============================================================================
# FIG 2: Context congruence and dual forward auditing branches (468 x 150 pt)
# Shared left context -> two independent right pipelines
# =============================================================================
def build_fig02() -> Path:
    prs, slide = new_slide(468, 150)

    # --- Left Panel (a): Ambient Context G[T] (x: 6..158, y: 6..144) ---
    add_box(slide, 6, 6, 152, 138, fill=SOFT_GRAY, border=MUTED, border_width=0.75, dash="dash", rounded=True, radius_adj=0.05)
    add_panel_label(slide, 11, 10, "a", "Ambient context  G[T]", accent=INK, w=142)

    # Context topology: s -> u -> [slot T] -> v -> t + bypass s -> (top) -> t
    p_s = (19.0, 74.0)
    p_u = (42.0, 74.0)
    p_v = (122.0, 74.0)
    p_t = (145.0, 74.0)

    # Bypass path (s -> top corners -> junction + -> t)
    add_line(slide, p_s[0], p_s[1] - 3.2, p_s[0], 35.0, color=MUTED, width=0.95, dash="dash")
    add_line(slide, p_s[0], 35.0, 122.0, 35.0, color=MUTED, width=0.95, dash="dash", arrow=True, arrow_size="sm")
    add_text(slide, 34, 24, 80, 11, "bypass path (record y)", size=7.5, color=MUTED, align=PP_ALIGN.CENTER)

    # Through-slot path
    add_edge(slide, p_s, p_u, r1=3.2, r2=3.0, color=INK, width=0.95)
    add_line(slide, p_u[0] + 3.0, p_u[1], 54.0, 74.0, color=INK, width=0.95, arrow=True, arrow_size="sm")

    # Slot box T
    add_box(slide, 54, 54, 54, 40, fill=WHITE, border=DAG, border_width=1.1, rounded=True, radius_adj=0.1)
    add_rich_text(slide, 56, 58, 50, 32, [
        [("Slot ", {"size": 8.0, "color": INK}), ("T", {"italic": True, "bold": True, "size": 8.6, "color": DAG})],
        [("private labels", {"size": 7.2, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 108.0, 74.0, p_v[0] - 3.2, 74.0, color=INK, width=0.95, arrow=True, arrow_size="sm")
    add_edge(slide, p_v, p_t, r1=3.0, r2=3.2, color=INK, width=0.95)

    # Empty-word merge junction (+) where bypass collides ONLY with internal empty word p_eps
    add_node(slide, 127.0, 35.0, radius=4.8, fill=OBS_FILL, border=OBS, border_width=0.95, label="+", label_size=8.5, label_color=OBS, label_bold=True)
    # Dashed orange arrow from slot T top-right to (+) representing internal empty word p_eps
    add_line(slide, 98.0, 54.0, 123.0, 39.0, color=OBS, width=1.0, dash="dash", arrow=True, arrow_size="sm")
    add_line(slide, 131.8, 35.0, p_t[0], 35.0, color=OBS, width=0.95)
    add_line(slide, p_t[0], 35.0, p_t[0], p_t[1] - 3.6, color=OBS, width=0.95, arrow=True, arrow_size="sm")

    add_rich_text(slide, 108, 44, 48, 12, [
        [("d", {"italic": True, "size": 8.0, "color": OBS}), ("y", {"italic": True, "sub": True, "size": 8.0, "color": OBS}),
         ("+", {"size": 8.0, "color": OBS}), ("c", {"italic": True, "size": 8.0, "color": OBS}),
         ("y", {"italic": True, "sub": True, "size": 8.0, "color": OBS}),
         ("p", {"italic": True, "size": 8.0, "color": OBS}), ("ε", {"italic": True, "sub": True, "size": 8.0, "color": OBS})]
    ])

    # Terminals & boundary nodes
    add_node(slide, *p_s, radius=3.3, fill=INK, border=INK)
    add_node(slide, *p_t, radius=3.3, fill=INK, border=INK)
    add_node(slide, *p_u, radius=2.7, fill=WHITE, border=INK)
    add_node(slide, *p_v, radius=2.7, fill=WHITE, border=INK)
    add_rich_text(slide, 15, 79, 10, 11, [[("s", {"italic": True, "size": 8.0, "color": INK})]])
    add_rich_text(slide, 141, 79, 10, 11, [[("t", {"italic": True, "size": 8.0, "color": INK})]])

    # Complete congruence invariant banner at bottom of (a)
    add_box(slide, 12, 104, 140, 34, fill=WHITE, border=INK, border_width=0.8, rounded=True, radius_adj=0.1)
    add_rich_text(slide, 14, 106, 136, 30, [
        [("Exact substitution invariant (all ", {"size": 7.4, "color": MUTED}), ("r", {"italic": True, "size": 7.4, "color": MUTED}), ("):", {"size": 7.4, "color": MUTED})],
        [("(", {"size": 8.6, "bold": True}),
         ("f", {"italic": True, "bold": True, "size": 8.6, "color": DAG}),
         ("T", {"italic": True, "sub": True, "size": 8.6, "color": DAG}),
         ("(r)", {"sup": True, "size": 8.2, "color": DAG}),
         (",  ", {"size": 8.6}),
         ("a", {"bold": True, "size": 8.6, "color": OBS}),
         ("T", {"italic": True, "sub": True, "size": 8.6, "color": OBS}),
         ("(ε))", {"size": 8.6, "bold": True, "color": OBS})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Dispatch fork arrows from (a) to the two conditional auditing branches (b) and (c)
    add_line(slide, 158, 56, 174, 42, color=DAG, width=1.1, arrow=True, arrow_size="sm")
    add_line(slide, 158, 92, 174, 108, color=TTSP, width=1.1, arrow=True, arrow_size="sm")

    # --- Upper Branch (b): General DAG Gap Convolution & FPTAS (x: 174..462, y: 6..72) ---
    add_box(slide, 174, 6, 288, 66, fill=DAG_FILL, border=DAG, border_width=0.9, dash="dash", rounded=True, radius_adj=0.06)
    add_panel_label(slide, 180, 9, "b", "General DAG auditing  (any fixed r, A ≥ 1)", accent=DAG, w=276)

    # 3 stage boxes + independent output box (x: 179..456 inside 174..462)
    add_box(slide, 179, 26, 66, 38, fill=WHITE, border=DAG, border_width=0.9, rounded=True)
    add_rich_text(slide, 181, 28, 62, 34, [
        [("Gap polynomials", {"bold": True, "size": 7.4, "color": INK})],
        [("g", {"italic": True, "size": 7.9, "color": DAG}), ("uv", {"italic": True, "sub": True, "size": 7.9, "color": DAG}), ("(z)", {"size": 7.9, "color": DAG})],
        [("A=1, r=1: GapDAG", {"size": 6.6, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 245, 45, 252, 45, color=DAG, width=1.0, arrow=True, arrow_size="sm")

    add_box(slide, 252, 26, 68, 38, fill=WHITE, border=DAG, border_width=0.9, rounded=True)
    add_rich_text(slide, 254, 28, 64, 34, [
        [("Gap convolution", {"bold": True, "size": 7.5, "color": INK})],
        [("p' = p g", {"italic": True, "size": 7.9, "color": DAG}), ("uv", {"italic": True, "sub": True, "size": 7.9, "color": DAG})],
        [("mod ", {"size": 7.6, "color": MUTED}), ("z", {"italic": True, "size": 7.9, "color": MUTED}), ("r+1", {"italic": True, "sup": True, "size": 7.9, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 320, 45, 327, 45, color=DAG, width=1.0, arrow=True, arrow_size="sm")

    add_box(slide, 327, 26, 70, 38, fill=WHITE, border=DAG, border_width=0.9, dash="dash", rounded=True)
    add_rich_text(slide, 329, 28, 66, 34, [
        [("Thinning", {"bold": True, "size": 7.5, "color": INK})],
        [("Exact hull or FPTAS", {"size": 6.7, "color": MUTED})],
        [("δ-core (r=1) / buckets", {"size": 6.6, "color": OBS})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 397, 45, 404, 45, color=DAG, width=1.0, arrow=True, arrow_size="sm")

    add_box(slide, 404, 26, 52, 38, fill=WHITE, border=INK, border_width=1.0, rounded=True)
    add_rich_text(slide, 405, 28, 50, 34, [
        [("d", {"bold": True, "size": 7.7}), (" → ", {"size": 7.5}),
         ("f", {"italic": True, "bold": True, "size": 8.1, "color": DAG}),
         ("T", {"italic": True, "sub": True, "size": 8.1, "color": DAG}),
         ("(r)", {"sup": True, "size": 7.7, "color": DAG}),
         ("(d)", {"size": 7.7, "bold": True})],
        [("exact / FPTAS", {"size": 6.8, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # --- Lower Branch (c): TTSP SP-EnvDP (x: 174..462, y: 78..144) ---
    add_box(slide, 174, 78, 288, 66, fill=TTSP_FILL, border=TTSP, border_width=0.9, dash="dash", rounded=True, radius_adj=0.06)
    add_panel_label(slide, 180, 81, "c", "TTSP SP-EnvDP  (r = 1, given SP decomposition tree)", accent=TTSP, w=276)

    add_box(slide, 180, 98, 60, 38, fill=WHITE, border=TTSP, border_width=0.9, rounded=True)
    add_rich_text(slide, 182, 100, 56, 34, [
        [("SP leaves", {"bold": True, "size": 7.8, "color": INK})],
        [("Single obs.", {"size": 7.2, "color": MUTED})],
        [("or silent arc", {"size": 7.2, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 240, 117, 250, 117, color=TTSP, width=1.0, arrow=True, arrow_size="sm")

    add_box(slide, 250, 98, 74, 38, fill=WHITE, border=TTSP, border_width=0.9, rounded=True)
    add_rich_text(slide, 252, 100, 70, 34, [
        [("Series / Parallel", {"bold": True, "size": 7.9, "color": INK})],
        [("Empty pair ", {"size": 7.6, "color": TTSP}), ("p", {"italic": True, "size": 8.0, "color": TTSP}), ("ε", {"italic": True, "sub": True, "size": 8.0, "color": TTSP})],
        [("+ nonempty hull", {"size": 7.3, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 324, 117, 334, 117, color=TTSP, width=1.0, arrow=True, arrow_size="sm")

    add_box(slide, 334, 98, 62, 38, fill=WHITE, border=TTSP, border_width=0.9, rounded=True)
    add_rich_text(slide, 336, 100, 58, 34, [
        [("Root merge", {"bold": True, "size": 7.8, "color": INK})],
        [("Upper convex", {"size": 7.2, "color": MUTED})],
        [("hull scan", {"size": 7.2, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_line(slide, 396, 117, 405, 117, color=TTSP, width=1.0, arrow=True, arrow_size="sm")

    add_box(slide, 405, 98, 51, 38, fill=WHITE, border=INK, border_width=1.0, rounded=True)
    add_rich_text(slide, 406, 100, 49, 34, [
        [("Exact ", {"size": 7.4, "color": TTSP}), ("f", {"italic": True, "bold": True, "size": 8.4, "color": TTSP}),
         ("T", {"italic": True, "sub": True, "size": 8.4, "color": TTSP}), ("(x)", {"size": 8.0})],
        [("bottom-up", {"size": 6.9, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    out = OUT_DIR / "fig02_context_auditing.pptx"
    prs.save(out)
    return out


# =============================================================================
# FIG 4: Single-deletion rigidity cores and multi-deletion witness families (468 x 150 pt)
# 3 equal-scale topology columns, no false arrows
# =============================================================================
def build_fig04() -> Path:
    prs, slide = new_slide(468, 150)

    # Vertical subtle column dividers (32% | 34% | 34%)
    add_line(slide, 150, 8, 150, 144, color=GRID, width=0.65)
    add_line(slide, 310, 8, 310, 144, color=GRID, width=0.65)

    # --- Column (a): One-gap funnel for max(H, x) (x: 6..146) ---
    add_panel_label(slide, 6, 8, "a", "One-gap funnel  (max(H, x))", accent=DAG, w=142)

    # Silent in-arborescence s -> {u1, u2}; 4 observed crossing edges beta_1..beta_4 -> {v1, v2}; silent out-arborescence -> t
    s_a = (18.0, 74.0)
    u1, u2 = (50.0, 50.0), (50.0, 98.0)
    v1, v2 = (104.0, 50.0), (104.0, 98.0)
    t_a = (136.0, 74.0)

    # Silent trees (dashed gray/blue)
    add_edge(slide, s_a, u1, r1=3.5, r2=3.0, color=DAG, width=1.0, dash="dash")
    add_edge(slide, s_a, u2, r1=3.5, r2=3.0, color=DAG, width=1.0, dash="dash")
    add_edge(slide, v1, t_a, r1=3.0, r2=3.5, color=DAG, width=1.0, dash="dash")
    add_edge(slide, v2, t_a, r1=3.0, r2=3.5, color=DAG, width=1.0, dash="dash")

    # 4 crossing observed edges beta_1..beta_4 (complete 2x2 bipartite gap!)
    add_edge(slide, u1, v1, r1=3.0, r2=3.0, color=INK, width=1.05, obs_tick=True)
    add_edge(slide, u1, v2, r1=3.0, r2=3.0, color=INK, width=1.05, obs_tick=True)
    add_edge(slide, u2, v1, r1=3.0, r2=3.0, color=INK, width=1.05, obs_tick=True)
    add_edge(slide, u2, v2, r1=3.0, r2=3.0, color=INK, width=1.05, obs_tick=True)

    # Subtle shaded gap column cue
    add_box(slide, 63, 35, 28, 78, fill=None, border=OBS, border_width=0.65, dash="sysDot", rounded=True, radius_adj=0.15)
    add_text(slide, 56, 24, 42, 11, "single gap", size=7.4, color=OBS, align=PP_ALIGN.CENTER)

    for p, is_term in [(s_a, True), (t_a, True), (u1, False), (u2, False), (v1, False), (v2, False)]:
        add_node(slide, *p, radius=3.4 if is_term else 2.8, fill=DAG if is_term else WHITE, border=DAG if is_term else INK)

    add_rich_text(slide, 11, 79, 12, 11, [[("s", {"italic": True, "bold": True, "size": 8.2, "color": DAG})]])
    add_rich_text(slide, 134, 79, 12, 11, [[("t", {"italic": True, "bold": True, "size": 8.2, "color": DAG})]])
    add_rich_text(slide, 70, 39, 16, 11, [[("β", {"italic": True, "size": 7.8, "color": OBS}), ("1", {"sub": True, "size": 7.8, "color": OBS})]])
    add_rich_text(slide, 70, 100, 16, 11, [[("β", {"italic": True, "size": 7.8, "color": OBS}), ("4", {"sub": True, "size": 7.8, "color": OBS})]])
    add_text(slide, 6, 120, 140, 24, "In-/out-arborescences + H=4\ncrossings → common record ε", size=7.5, color=MUTED)

    # --- Column (b): Spine-arborescence for x + H (x: 156..304) ---
    add_panel_label(slide, 156, 8, "b", "Spine–arborescence  (x + H)", accent=TTSP, w=150)

    # Horizontal silent spine s = v0 -> v1 -> v2 -> v3 -> v4 = t with bridge alpha on one hop?
    # Wait: exact spine-arborescence for x+H has silent spine v0->v1->v2->v3->v4 (exact path for eps = 1)
    # plus observed bridge/chords: chords (v0->v2, v0->v3, v1->v3, v1->v4) giving H=4 1-deletion paths for eps!
    sx = [166.0, 198.0, 230.0, 262.0, 294.0]
    sy = 84.0
    spine = [(x, sy) for x in sx]

    # Silent spine edges (bold solid/dashed TTSP)
    for k in range(4):
        add_edge(slide, spine[k], spine[k + 1], r1=3.2, r2=3.2, color=TTSP, width=1.4, dash="dash")

    # 4 observed chords plotted cleanly via elevated midpoint arcs (2 above, 2 below) so simple DAG & zero overlap!
    # Wait: in a simple DAG each chord is a single direct edge (v_i -> v_j), drawn as clean curved or piecewise-free?
    # Let's draw a 2-row staggered spine (gentle arch) so ALL 4 observed chords are straight direct single edges!
    spine_arch = [(166.0, 92.0), (197.0, 68.0), (230.0, 58.0), (263.0, 68.0), (294.0, 92.0)]
    # Redraw cleanly using spine_arch? Wait — let's build spine_arch directly instead of drawing twice!
    prs_b_clean = True
    # Remove the 4 spine lines we just added and rebuild cleanly with spine_arch!
    # Actually better: never add them twice — let's write spine_arch directly below!
    # (Wait: this is source code, let's just write spine_arch right here cleanly!)
    return _finish_fig04_clean()


def _finish_fig04_clean() -> Path:
    prs, slide = new_slide(468, 150)
    add_line(slide, 150, 8, 150, 144, color=GRID, width=0.65)
    add_line(slide, 310, 8, 310, 144, color=GRID, width=0.65)

    # --- Column (a): One-gap funnel for max(H, x) ---
    add_panel_label(slide, 6, 8, "a", "One-gap funnel  (max(H, x))", accent=DAG, w=142)
    s_a = (18.0, 74.0)
    u1, u2 = (50.0, 50.0), (50.0, 98.0)
    v1, v2 = (104.0, 50.0), (104.0, 98.0)
    t_a = (136.0, 74.0)

    add_edge(slide, s_a, u1, r1=3.4, r2=3.0, color=DAG, width=1.0, dash="dash")
    add_edge(slide, s_a, u2, r1=3.4, r2=3.0, color=DAG, width=1.0, dash="dash")
    add_edge(slide, v1, t_a, r1=3.0, r2=3.4, color=DAG, width=1.0, dash="dash")
    add_edge(slide, v2, t_a, r1=3.0, r2=3.4, color=DAG, width=1.0, dash="dash")

    add_edge(slide, u1, v1, r1=3.0, r2=3.0, color=INK, width=1.0, obs_tick=True, tick_t=0.50)
    add_edge(slide, u1, v2, r1=3.0, r2=3.0, color=INK, width=1.0, obs_tick=True, tick_t=0.33)
    add_edge(slide, u2, v1, r1=3.0, r2=3.0, color=INK, width=1.0, obs_tick=True, tick_t=0.33)
    add_edge(slide, u2, v2, r1=3.0, r2=3.0, color=INK, width=1.0, obs_tick=True, tick_t=0.50)

    add_box(slide, 61, 34, 32, 78, fill=None, border=OBS, border_width=0.65, dash="sysDot", rounded=True, radius_adj=0.14)
    add_text(slide, 54, 22, 46, 11, "single gap", size=7.6, color=OBS, align=PP_ALIGN.CENTER)

    for p, is_term in [(s_a, True), (t_a, True), (u1, False), (u2, False), (v1, False), (v2, False)]:
        add_node(slide, *p, radius=3.4 if is_term else 2.8, fill=DAG if is_term else WHITE, border=DAG if is_term else INK)

    add_rich_text(slide, 7, 79, 26, 11, [[("s=u", {"italic": True, "bold": True, "size": 8.0, "color": DAG})]])
    add_rich_text(slide, 127, 79, 24, 11, [[("v=t", {"italic": True, "bold": True, "size": 8.0, "color": DAG})]])
    add_rich_text(slide, 71, 36, 18, 12, [[("β", {"italic": True, "size": 8.0, "color": OBS}), ("1", {"sub": True, "size": 8.0, "color": OBS})]])
    add_rich_text(slide, 71, 100, 18, 12, [[("β", {"italic": True, "size": 8.0, "color": OBS}), ("4", {"sub": True, "size": 8.0, "color": OBS})]])
    add_text(slide, 6, 120, 140, 24, "In-/out-arborescences + H=4\ncrossings → common record ε", size=7.5, color=MUTED)

    # --- Column (b): Spine-arborescence for x + H (gentle arched spine -> straight direct chords!) ---
    add_panel_label(slide, 156, 8, "b", "Spine–arborescence  (x + H)", accent=TTSP, w=150)

    # 5 spine nodes on a clean convex arch so ALL 4 observed chords are straight non-overlapping direct edges!
    sp = [(166.0, 96.0), (192.0, 62.0), (230.0, 46.0), (268.0, 62.0), (294.0, 96.0)]
    # Silent spine edges (bold dashed TTSP)
    for k in range(4):
        add_edge(slide, sp[k], sp[k + 1], r1=3.2, r2=3.2, color=TTSP, width=1.35, dash="dash")
    # 4 observed shortcut chords (0->2, 0->4, 1->3, 2->4): straight direct arcs below the arch!
    chords = [(0, 2), (1, 3), (2, 4), (0, 4)]
    for i, j in chords:
        add_edge(slide, sp[i], sp[j], r1=3.2, r2=3.2, color=INK, width=0.95, obs_tick=True)

    for idx, p in enumerate(sp):
        is_term = idx in (0, 4)
        add_node(slide, *p, radius=3.4 if is_term else 2.8, fill=TTSP if is_term else WHITE, border=TTSP if is_term else INK)

    add_rich_text(slide, 159, 100, 12, 11, [[("s", {"italic": True, "bold": True, "size": 8.2, "color": TTSP})]])
    add_rich_text(slide, 293, 100, 12, 11, [[("t", {"italic": True, "bold": True, "size": 8.2, "color": TTSP})]])
    add_text(slide, 198, 30, 66, 11, "silent spine (1)", size=7.5, color=TTSP, align=PP_ALIGN.CENTER)
    add_text(slide, 196, 98, 70, 11, "4 observed chords", size=7.5, color=OBS, align=PP_ALIGN.CENTER)
    add_text(slide, 156, 120, 148, 24, "Spine gives exact ε; deleting\nany chord adds 1-del. witness", size=7.5, color=MUTED)

    # --- Column (c): Multi-deletion constructions (r >= 2) ---
    add_panel_label(slide, 316, 8, "c", "Multi-deletion  (r ≥ 2)", accent=SHARED, w=148)

    # Top mini-diagram: Balanced 2-stage fan (zero-layer product P_r(b))
    add_rich_text(slide, 316, 22, 148, 12, [
        [("Balanced ", {"bold": True, "size": 7.8, "color": DAG}),
         ("r", {"italic": True, "bold": True, "size": 7.8, "color": DAG}),
         ("-stage fan  →  ", {"bold": True, "size": 7.8, "color": DAG}),
         ("P", {"italic": True, "bold": True, "size": 8.0, "color": DAG}),
         ("r", {"italic": True, "sub": True, "bold": True, "size": 8.0, "color": DAG}),
         ("(", {"bold": True, "size": 8.0, "color": DAG}),
         ("b", {"italic": True, "bold": True, "size": 8.0, "color": DAG}),
         (")", {"bold": True, "size": 8.0, "color": DAG})]
    ])
    f0, f1, f2 = (324.0, 52.0), (388.0, 52.0), (452.0, 52.0)
    # Stage 1: 3 observed parallel leaves via midpoints
    for dy in (-13.0, 0.0, 13.0):
        m = (356.0, 52.0 + dy)
        add_edge(slide, f0, m, r1=3.0, r2=2.2, color=INK, width=0.85, obs_tick=True)
        add_edge(slide, m, f1, r1=2.2, r2=3.0, color=MUTED, width=0.8, dash="dash")
        add_node(slide, *m, radius=2.1, fill=WHITE, border=MUTED)
    # Stage 2: 3 observed parallel leaves via midpoints
    for dy in (-13.0, 0.0, 13.0):
        m = (420.0, 52.0 + dy)
        add_edge(slide, f1, m, r1=3.0, r2=2.2, color=INK, width=0.85, obs_tick=True)
        add_edge(slide, m, f2, r1=2.2, r2=3.0, color=MUTED, width=0.8, dash="dash")
        add_node(slide, *m, radius=2.1, fill=WHITE, border=MUTED)
    for p in (f0, f1, f2):
        add_node(slide, *p, radius=3.0, fill=DAG if p != f1 else WHITE, border=DAG)
    add_text(slide, 316, 69, 148, 11, "Pick 1 leaf per stage (product)", size=7.3, color=MUTED)

    add_line(slide, 316, 82, 460, 82, color=GRID, width=0.6)

    # Bottom mini-diagram: Optional-label chord spine (full-word binomial C(b, r))
    add_rich_text(slide, 316, 85, 148, 12, [
        [("Optional spine  →  C(", {"bold": True, "size": 7.6, "color": SHARED}),
         ("b, r", {"italic": True, "bold": True, "size": 7.6, "color": SHARED}),
         (")", {"bold": True, "size": 7.6, "color": SHARED})]
    ])
    cpts = [(324.0, 112.0), (366.0, 112.0), (408.0, 112.0), (450.0, 112.0)]
    for k in range(3):
        # Silent lower hop
        add_edge(slide, cpts[k], cpts[k + 1], r1=3.0, r2=3.0, color=SHARED, width=1.1, dash="dash")
        # Observed upper optional branch via midpoint
        m = ((cpts[k][0] + cpts[k + 1][0]) * 0.5, 99.0)
        add_edge(slide, cpts[k], m, r1=3.0, r2=2.1, color=INK, width=0.85, obs_tick=True)
        add_edge(slide, m, cpts[k + 1], r1=2.1, r2=3.0, color=MUTED, width=0.8, dash="dash")
        add_node(slide, *m, radius=2.0, fill=WHITE, border=OBS)
    for idx, p in enumerate(cpts):
        add_node(slide, *p, radius=3.0, fill=SHARED if idx in (0, 3) else WHITE, border=SHARED)
    add_rich_text(slide, 316, 124, 148, 22, [
        [("Choose ", {"size": 7.5, "color": MUTED}), ("r", {"italic": True, "size": 7.5, "color": MUTED}),
         (" of ", {"size": 7.5, "color": MUTED}), ("b", {"italic": True, "size": 7.5, "color": MUTED}),
         (" stages; beats fan", {"size": 7.5, "color": MUTED})],
        [("by ", {"size": 7.5, "color": MUTED}), ("r", {"italic": True, "bold": True, "size": 8.0, "color": SHARED}),
         ("r", {"italic": True, "sup": True, "bold": True, "size": 8.0, "color": SHARED}),
         ("/", {"size": 8.0, "bold": True, "color": SHARED}), ("r", {"italic": True, "bold": True, "size": 8.0, "color": SHARED}),
         ("!", {"bold": True, "size": 8.0, "color": SHARED}), (" as ", {"size": 7.5, "color": MUTED}),
         ("b", {"italic": True, "size": 7.5, "color": MUTED}), (" → ∞", {"size": 7.5, "color": MUTED})],
    ])

    out = OUT_DIR / "fig04_extremal_witnesses.pptx"
    prs.save(out)
    return out


# =============================================================================
# SF1: Private guards & shared suffix counters (468 x 152 pt)
# Left deletion pooling vs right shared counter
# =============================================================================
def build_sf01() -> Path:
    prs, slide = new_slide(468, 152)

    add_line(slide, 234, 8, 234, 146, color=GRID, width=0.7)

    # --- Left Panel (a): Single vs. Double Private Guards (x: 6..228) ---
    add_panel_label(slide, 6, 8, "a", "Private guards prevent empty-word pooling", accent=OBS, w=220)

    # Sub-box 1: Single guard (depth 2, pools at eps)
    add_box(slide, 8, 24, 218, 54, fill=OBS_FILL, border=OBS, border_width=0.75, dash="dash", rounded=True, radius_adj=0.08)
    add_text(slide, 13, 27, 208, 11, "Single guard (d* ≤ 2): 1 deletion pools into ε", size=7.7, bold=True, color=OBS)

    add_box(slide, 16, 42, 48, 14, fill=WHITE, border=INK, border_width=0.8, rounded=True)
    add_rich_text(slide, 18, 42.5, 44, 13, [[("piece 1: ", {"size": 7.5}), ("g", {"italic": True, "bold": True, "size": 8.0, "color": OBS}), ("1", {"sub": True, "size": 8.0, "color": OBS})]], align=PP_ALIGN.CENTER)

    add_box(slide, 16, 60, 48, 14, fill=WHITE, border=INK, border_width=0.8, rounded=True)
    add_rich_text(slide, 18, 60.5, 44, 13, [[("piece 2: ", {"size": 7.5}), ("g", {"italic": True, "bold": True, "size": 8.0, "color": OBS}), ("2", {"sub": True, "size": 8.0, "color": OBS})]], align=PP_ALIGN.CENTER)

    # Converging deletion arrows into single pooled node ε
    add_line(slide, 64, 49, 108, 56, color=OBS, width=1.0, arrow=True, arrow_size="sm")
    add_line(slide, 64, 67, 108, 60, color=OBS, width=1.0, arrow=True, arrow_size="sm")
    add_text(slide, 70, 40, 34, 10, "−1 del.", size=7.2, color=OBS, align=PP_ALIGN.CENTER)

    add_box(slide, 110, 45, 110, 26, fill=WHITE, border=OBS, border_width=1.0, rounded=True)
    add_rich_text(slide, 112, 46, 106, 24, [
        [("Pooled at ", {"size": 7.8, "color": INK}), ("ε", {"italic": True, "bold": True, "size": 8.2, "color": OBS}), (" (sum ", {"size": 7.8}), ("S", {"italic": True, "size": 8.0}), ("+", {"sub": True, "size": 8.0}), (")", {"size": 7.8})],
        [("Valid iff ", {"size": 7.6, "color": MUTED}), ("S", {"italic": True, "size": 8.0, "color": MUTED}), ("+", {"sub": True, "size": 8.0, "color": MUTED}), ("(", {"size": 7.6, "color": MUTED}), ("F", {"italic": True, "size": 7.6, "color": MUTED}), (") ≤ ", {"size": 7.6, "color": MUTED}), ("F", {"italic": True, "size": 7.6, "color": MUTED}), ("(1)", {"size": 7.6, "color": MUTED})],
    ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Sub-box 2: Double guards (depth <= 3, isolated)
    add_box(slide, 8, 84, 218, 58, fill=DAG_FILL, border=DAG, border_width=0.75, dash="dash", rounded=True, radius_adj=0.08)
    add_text(slide, 13, 87, 208, 11, "Double guards (depth ≤ 3): 1 deletion stays disjoint", size=7.7, bold=True, color=DAG)

    add_box(slide, 16, 102, 52, 14, fill=WHITE, border=INK, border_width=0.8, rounded=True)
    add_rich_text(slide, 18, 102.5, 48, 13, [[("g", {"italic": True, "bold": True, "size": 8.0, "color": DAG}), ("1", {"sub": True, "size": 8.0, "color": DAG}), (" h", {"italic": True, "bold": True, "size": 8.0, "color": DAG}), ("1", {"sub": True, "size": 8.0, "color": DAG})]], align=PP_ALIGN.CENTER)

    add_box(slide, 16, 122, 52, 14, fill=WHITE, border=INK, border_width=0.8, rounded=True)
    add_rich_text(slide, 18, 122.5, 48, 13, [[("g", {"italic": True, "bold": True, "size": 8.0, "color": DAG}), ("2", {"sub": True, "size": 8.0, "color": DAG}), (" h", {"italic": True, "bold": True, "size": 8.0, "color": DAG}), ("2", {"sub": True, "size": 8.0, "color": DAG})]], align=PP_ALIGN.CENTER)

    add_line(slide, 68, 109, 110, 109, color=DAG, width=1.0, arrow=True, arrow_size="sm")
    add_line(slide, 68, 129, 110, 129, color=DAG, width=1.0, arrow=True, arrow_size="sm")
    add_text(slide, 74, 114, 32, 10, "−1 del.", size=7.2, color=DAG, align=PP_ALIGN.CENTER)

    add_box(slide, 110, 101, 110, 16, fill=WHITE, border=DAG, border_width=0.9, rounded=True)
    add_rich_text(slide, 112, 102.5, 106, 13, [[("{", {"size": 8.0, "color": DAG}), ("g", {"italic": True, "size": 8.0, "color": DAG}), ("1", {"sub": True, "size": 8.0, "color": DAG}), (", ", {"size": 8.0, "color": DAG}), ("h", {"italic": True, "size": 8.0, "color": DAG}), ("1", {"sub": True, "size": 8.0, "color": DAG}), ("}  (isolated)", {"size": 7.6, "color": INK})]], align=PP_ALIGN.CENTER)

    add_box(slide, 110, 121, 110, 16, fill=WHITE, border=DAG, border_width=0.9, rounded=True)
    add_rich_text(slide, 112, 122.5, 106, 13, [[("{", {"size": 8.0, "color": DAG}), ("g", {"italic": True, "size": 8.0, "color": DAG}), ("2", {"sub": True, "size": 8.0, "color": DAG}), (", ", {"size": 8.0, "color": DAG}), ("h", {"italic": True, "size": 8.0, "color": DAG}), ("2", {"sub": True, "size": 8.0, "color": DAG}), ("}  (isolated)", {"size": 7.6, "color": INK})]], align=PP_ALIGN.CENTER)

    # --- Right Panel (b): Shared Suffix Counter DAG (x: 242..462) ---
    add_panel_label(slide, 242, 8, "b", "Shared suffix counter (single sink t)", accent=SHARED, w=220)

    # Two independent guarded entries on left column
    e1 = (264.0, 52.0)
    e2 = (264.0, 104.0)

    # Shared suffix DAG framed in purple (anchored to nsdi25-037_fig4 shared DAG frame)
    add_box(slide, 314, 26, 144, 104, fill=SHARED_FILL, border=SHARED, border_width=0.95, dash="dash", rounded=True, radius_adj=0.06)
    add_text(slide, 320, 29, 134, 11, "Shared silent suffix DAG", size=7.7, bold=True, color=SHARED)

    # Binary doubling counter inside shared frame:
    # q1 (weight 1 -> t directly), q2 (weight 2 -> 2 paths via m_a, m_b -> t), and q1->t!
    # Entry 1 connects ONLY to q2 -> exactly 2 silent paths to t!
    # Entry 2 connects to BOTH q2 and q1 -> 2 + 1 = 3 silent paths to t!
    q2 = (340.0, 56.0)
    q1 = (340.0, 104.0)
    ma = (392.0, 48.0)
    mb = (392.0, 74.0)
    t_s = (437.0, 82.0)

    # Entry connections (private entry wires)
    add_edge(slide, e1, q2, r1=3.6, r2=3.4, color=INK, width=1.05, obs_tick=True)
    add_edge(slide, e2, q2, r1=3.6, r2=3.4, color=INK, width=1.05, obs_tick=True)
    add_edge(slide, e2, q1, r1=3.6, r2=3.4, color=INK, width=1.05, obs_tick=True)

    # Shared internal silent edges (purple)
    add_edge(slide, q2, ma, r1=3.4, r2=2.8, color=SHARED, width=1.0, dash="dash")
    add_edge(slide, q2, mb, r1=3.4, r2=2.8, color=SHARED, width=1.0, dash="dash")
    add_edge(slide, ma, t_s, r1=2.8, r2=3.8, color=SHARED, width=1.0, dash="dash")
    add_edge(slide, mb, t_s, r1=2.8, r2=3.8, color=SHARED, width=1.0, dash="dash")
    add_edge(slide, q1, t_s, r1=3.4, r2=3.8, color=SHARED, width=1.0, dash="dash")

    # Nodes
    add_node(slide, *e1, radius=3.6, fill=DAG, border=DAG)
    add_node(slide, *e2, radius=3.6, fill=TTSP, border=TTSP)
    add_node(slide, *q2, radius=3.4, fill=WHITE, border=SHARED, border_width=1.0)
    add_node(slide, *q1, radius=3.4, fill=WHITE, border=SHARED, border_width=1.0)
    add_node(slide, *ma, radius=2.6, fill=WHITE, border=SHARED)
    add_node(slide, *mb, radius=2.6, fill=WHITE, border=SHARED)
    add_node(slide, *t_s, radius=3.8, fill=SHARED, border=SHARED)

    # Clear path-count annotations
    add_text(slide, 240, 34, 68, 12, "Entry 1: 2 paths", size=7.6, bold=True, color=DAG)
    add_text(slide, 240, 111, 68, 12, "Entry 2: 3 paths", size=7.6, bold=True, color=TTSP)
    add_text(slide, 328, 43, 28, 11, "w=2", size=7.4, bold=True, color=SHARED, align=PP_ALIGN.CENTER)
    add_text(slide, 328, 110, 28, 11, "w=1", size=7.4, bold=True, color=SHARED, align=PP_ALIGN.CENTER)
    add_rich_text(slide, 443, 76, 12, 11, [[("t", {"italic": True, "bold": True, "size": 8.6, "color": SHARED})]])
    add_text(slide, 242, 134, 218, 12, "Shared arcs charged once; TTSP must duplicate counters.", size=7.4, color=MUTED)

    out = OUT_DIR / "sf01_guards_sharing.pptx"
    prs.save(out)
    return out


def main() -> None:
    built = [build_fig01(), build_fig02(), build_fig04(), build_sf01()]
    for p in built:
        print(f"BUILT PPTX: {p} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

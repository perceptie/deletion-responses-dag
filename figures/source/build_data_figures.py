#!/usr/bin/env python3
"""Build all seven quantitative Matplotlib figures directly from archived experimental records.

Unified visual style matching build_pptx_figures.py:
  - Canvas width locked to elsarticle 3p single-column 468 TeX pt (1 in = 72.27 TeX pt)
  - Embedded Times New Roman + STIX Times math (pdf.fonttype = 42, svg.fonttype = none)
  - Unified 5-role semantic color palette (#285782, #16746C, #71528D, #AB5425, #222222/#747A80/#DCE0E3)
"""

from __future__ import annotations

import csv
import json
import math
import os
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import numpy as np

_SCRIPT_DIR = Path(__file__).resolve().parent
if os.environ.get("ARTIFACT_DIR"):
    V4 = Path(os.environ["ARTIFACT_DIR"]).resolve()
elif len(_SCRIPT_DIR.parents) >= 2 and (_SCRIPT_DIR.parents[1] / "corridor_case_study").is_dir():
    V4 = _SCRIPT_DIR.parents[1]
else:
    raise FileNotFoundError("Cannot locate experimental artifact root; set ARTIFACT_DIR.")
OUT_DIR = Path(os.environ.get("FIG_OUT_DIR", str(_SCRIPT_DIR.parent / "assets"))).resolve()
OUT_DIR.mkdir(parents=True, exist_ok=True)

TEX_PT_PER_IN = 72.27

# Unified AMC semantic palette (identical to build_pptx_figures.py)
INK = "#222222"
MUTED = "#747A80"
GRID = "#DCE0E3"
DAG = "#285782"
TTSP = "#16746C"
SHARED = "#71528D"
OBS = "#AB5425"
PLANAR = "#5A6570"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "TeX Gyre Termes"],
    "mathtext.fontset": "stix",
    "font.size": 8.2,
    "axes.titlesize": 8.6,
    "axes.labelsize": 8.2,
    "xtick.labelsize": 7.6,
    "ytick.labelsize": 7.6,
    "legend.fontsize": 7.4,
    "axes.edgecolor": INK,
    "axes.linewidth": 0.7,
    "xtick.color": INK,
    "ytick.color": INK,
    "text.color": INK,
    "xtick.major.width": 0.65,
    "ytick.major.width": 0.65,
    "xtick.major.size": 2.8,
    "ytick.major.size": 2.8,
    "xtick.minor.size": 1.6,
    "ytick.minor.size": 1.6,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.5,
    "grid.linestyle": "-",
    "axes.axisbelow": True,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    "savefig.facecolor": "white",
    "figure.facecolor": "white",
})


def make_fig(w_pt: float, h_pt: float):
    return plt.figure(figsize=(w_pt / TEX_PT_PER_IN, h_pt / TEX_PT_PER_IN), dpi=300)


def clean_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def q1_med_q3(vals: List[float]) -> Tuple[float, float, float]:
    arr = np.asarray(vals, dtype=float)
    q1, med, q3 = np.percentile(arr, [25, 50, 75], method="linear")
    return float(q1), float(med), float(q3)


def q1_med_q3_log2_ints(int_strs: List[str]) -> Tuple[float, float, float]:
    """Compute exact type-7 quartiles on arbitrary-precision integers, then take log2."""
    xs = sorted(int(s) for s in int_strs)
    n = len(xs)
    def pct(p: float) -> float:
        idx = p * (n - 1)
        lo = int(math.floor(idx))
        hi = int(math.ceil(idx))
        if lo == hi:
            return math.log2(xs[lo])
        frac = idx - lo
        # Exact linear interpolation in integer space via float log2 safely handles huge ints
        # Since xs[hi] can be 10^50, compute log2(xs[lo] * (1-frac) + xs[hi] * frac) via bit_length scaling
        scale = max(xs[lo].bit_length(), xs[hi].bit_length()) - 50
        if scale > 0:
            v_lo = xs[lo] / (1 << scale)
            v_hi = xs[hi] / (1 << scale)
            return math.log2(v_lo * (1.0 - frac) + v_hi * frac) + scale
        return math.log2(xs[lo] * (1.0 - frac) + xs[hi] * frac)
    return pct(0.25), pct(0.50), pct(0.75)


def save_all(fig, stem: str) -> None:
    for ext in ("pdf", "svg", "png"):
        kw = {"dpi": 300} if ext == "png" else {}
        fig.savefig(OUT_DIR / f"{stem}.{ext}", **kw)
    plt.close(fig)
    print(f"SAVED {stem}.{{pdf,svg,png}}")


def wcag_contrast(hex_bg: str, hex_fg: str) -> float:
    def lum(hx: str) -> float:
        hx = hx.lstrip("#")
        rgb = [int(hx[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    l1, l2 = lum(hex_bg), lum(hex_fg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


# =============================================================================
# FIG 3: Treewidth–budget sharing trade-off and explicit constant-tw collapse
# Canvas: 468 x 156 pt
# =============================================================================
def build_fig03() -> None:
    tw_dir = V4 / "synthesis_and_treewidth" / "treewidth" / "results"
    rand_by_ms: Dict[Tuple[int, int], List[Tuple[float, float]]] = defaultdict(list)
    with (tw_dir / "v3c_tw_random_raw.csv").open() as f:
        for row in csv.DictReader(f):
            rand_by_ms[(int(row["m"]), int(row["s"]))].append((float(row["tw_ub"]), float(row["B"])))

    collapse: Dict[str, List[Tuple[int, float, int]]] = defaultdict(list)
    with (tw_dir / "v3c_tw_collapse.csv").open() as f:
        for row in csv.DictReader(f):
            collapse[row["family"]].append((int(row["m"]), float(row["B"]), int(row["structural_bound"])))
    for fam in collapse:
        collapse[fam].sort()

    fig = make_fig(468, 156)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.16, 1.0], left=0.105, right=0.985, bottom=0.22, top=0.84, wspace=0.16)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1], sharey=ax1)
    clean_axes(ax1)
    clean_axes(ax2)

    # Panel (a): Random DAG-BlockShared(s) sweep ordered strictly by block size s
    m_styles = {
        16:  (SHARED, "o", "-",  "m = 16"),
        32:  (DAG,    "s", "--", "m = 32"),
        64:  (TTSP,   "^", "-.", "m = 64"),
        128: (OBS,    "D", ":",  "m = 128"),
    }
    for m in (16, 32, 64, 128):
        col, mk, ls, lbl = m_styles[m]
        s_vals = sorted(s for (mm, s) in rand_by_ms if mm == m)
        xs, ys, ylo, yhi = [], [], [], []
        for s in s_vals:
            pts = rand_by_ms[(m, s)]
            _, w_med, _ = q1_med_q3([p[0] for p in pts])
            bq1, bmed, bq3 = q1_med_q3([p[1] for p in pts])
            xs.append(w_med)
            ys.append(bmed)
            ylo.append(bmed - bq1)
            yhi.append(bq3 - bmed)
        ax1.errorbar(
            xs, ys, yerr=[ylo, yhi], color=col, marker=mk, linestyle=ls,
            linewidth=1.15, markersize=3.8, markerfacecolor="white", markeredgewidth=0.95,
            elinewidth=0.8, capsize=1.8, label=lbl,
        )
    ax1.set_xscale("log", base=2)
    ax1.set_yscale("log")
    ax1.set_xticks([4, 8, 16, 32, 64, 128])
    ax1.set_xticklabels(["4", "8", "16", "32", "64", "128"])
    ax1.set_xlim(2.5, 175)
    ax1.set_ylim(420, 3.0e5)
    ax1.set_xlabel("Median certified treewidth upper bound $w$")
    ax1.set_ylabel("Compiled budget $B = V + E$")
    ax1.set_title("(a) Generic block sharing (10 seeds/cell)", loc="left", fontweight="bold", pad=5)
    ax1.legend(frameon=False, loc="upper right", ncol=2, handlelength=1.6, columnspacing=0.8, fontsize=7.2)
    # Direction arrow cue in open lower-right area: increasing block size s reduces B while raising w
    ax1.annotate(
        "larger block $s$", xy=(135, 680), xytext=(50, 1450),
        arrowprops=dict(arrowstyle="->", color=MUTED, lw=0.75),
        fontsize=7.3, color=MUTED,
    )

    # Panel (b): Explicit O(m log m) constant-treewidth collapse constructions
    fam_styles = [
        ("zero",     TTSP,   "o", "-",  "Zero ($\\mathrm{tw} \\leq 2$)"),
        ("square",   DAG,    "s", "--", "Square ($\\mathrm{tw} \\leq 5$)"),
        ("rotation", SHARED, "^", "-.", "Rotation ($\\mathrm{tw} \\leq 6$)"),
        ("sha256",   OBS,    "D", ":",  "SHA-256 ($\\mathrm{tw} \\leq 5$)"),
    ]
    for fam, col, mk, ls, lbl in fam_styles:
        pts = collapse[fam]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax2.plot(
            xs, ys, color=col, marker=mk, linestyle=ls,
            linewidth=1.2, markersize=4.0, markerfacecolor=col, markeredgecolor="white",
            markeredgewidth=0.4, label=lbl,
        )
    ax2.set_xscale("log", base=2)
    ax2.set_xticks([16, 32, 64, 128])
    ax2.set_xticklabels(["16", "32", "64", "128"])
    ax2.set_xlim(13, 155)
    ax2.tick_params(labelleft=False)
    ax2.set_xlabel("Target width $m$")
    ax2.set_title("(b) Explicit $O(m\\log m)$ constant-width targets", loc="left", fontweight="bold", pad=5)
    ax2.legend(frameon=False, loc="upper left", handlelength=1.6, fontsize=7.2, borderaxespad=0.3, labelspacing=0.28)

    save_all(fig, "fig03_treewidth_tradeoff")


# =============================================================================
# FIG 5: Path growth rates and prefix-capacity hierarchy with width-8 zoom
# Canvas: 468 x 152 pt
# =============================================================================
def build_fig05() -> None:
    cert_dir = V4 / "certificates" / "round2_probeB_ttsp_hierarchy"
    cert = json.loads((cert_dir / "certify.json").read_text())
    bver = json.loads((cert_dir / "bounded_verify.json").read_text())
    w_rates = {int(row["width"]): float(row["rate"]) for row in bver if int(row["q"]) == 9}

    gamma_dag = math.log2(5.0) / 10.0
    gamma_ttsp = math.log2(5.0) / 11.0
    alpha_dag = math.log2(5.0) / 5.0
    naive_ttsp = 2.0 * gamma_ttsp
    ttsp_lb = float(cert["grammar"]["rate"])
    ttsp_ub = float(cert["strict_upper"]["upper"])
    planar_lb = float(cert["planar_lower"])
    w8_lb = w_rates[8]
    w10_lb = w_rates[10]

    fig = make_fig(468, 156)
    gs = GridSpec(1, 3, figure=fig, width_ratios=[0.85, 1.45, 1.30], left=0.14, right=0.985, bottom=0.22, top=0.76, wspace=0.38)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])
    for ax in (ax1, ax2, ax3):
        clean_axes(ax)
        ax.grid(axis="x", color=GRID, linewidth=0.5)
        ax.grid(axis="y", visible=False)

    # Panel (a): Physical path-growth exponents gamma
    ax1.scatter([gamma_dag], [1], color=DAG, marker="D", s=34, zorder=4)
    ax1.scatter([gamma_ttsp], [0], color=TTSP, marker="D", s=34, zorder=4)
    ax1.set_yticks([0, 1])
    ax1.set_yticklabels(["TTSP", "DAG &\nplanar tw=3"])
    ax1.set_ylim(-0.6, 1.65)
    ax1.set_xlim(0.203, 0.242)
    ax1.set_xticks([0.21, 0.22, 0.23, 0.24])
    ax1.text(gamma_dag, 1.22, r"$\frac{\log_2 5}{10}$", ha="center", va="bottom", fontsize=7.8, color=DAG)
    ax1.text(gamma_ttsp, 0.22, r"$\frac{\log_2 5}{11}$", ha="center", va="bottom", fontsize=7.8, color=TTSP)
    ax1.set_xlabel(r"Path exponent $\gamma$")
    ax1.set_title("(a) Path growth", loc="left", fontweight="bold", pad=5)

    # Panel (b): Prefix-capacity exponents & certified bounds by graph class
    rows = [
        ("TTSP",       0, TTSP,   "bracket", (ttsp_lb, ttsp_ub)),
        ("Planar",     1, PLANAR, "lb",      planar_lb),
        (r"tw $\leq 8$",  2, SHARED, "lb",      w8_lb),
        (r"tw $\leq 10$", 3, SHARED, "lb",      w10_lb),
        ("DAG",        4, DAG,    "exact",   alpha_dag),
    ]
    ax2.axvline(naive_ttsp, color=MUTED, linestyle=":", linewidth=0.8, zorder=1)
    for lbl, y, col, kind, val in rows:
        if kind == "bracket":
            lo, hi = val
            ax2.plot([lo, hi], [y, y], color=col, linewidth=1.8, zorder=3)
            ax2.scatter([lo], [y], color=col, marker=">", s=30, zorder=4)
            ax2.scatter([hi], [y], color=col, marker="<", s=30, zorder=4)
        elif kind == "lb":
            ax2.scatter([val], [y], color=col, marker=">", s=32, zorder=4)
        else:
            ax2.scatter([val], [y], color=col, marker="D", s=32, zorder=4)
    ax2.set_yticks([r[1] for r in rows])
    ax2.set_yticklabels([r[0] for r in rows])
    ax2.set_ylim(-0.6, 4.65)
    ax2.set_xlim(0.31, 0.485)
    ax2.set_xticks([0.33, 0.38, 0.42, 0.46])
    ax2.text(alpha_dag - 0.004, 4.18, r"$\frac{\log_2 5}{5}$", ha="right", va="bottom", fontsize=7.6, color=DAG)
    ax2.text(naive_ttsp - 0.002, 4.28, r"$2\gamma_{\mathcal{S}}$", ha="right", va="bottom", fontsize=7.2, color=MUTED)
    ax2.set_xlabel(r"Prefix-capacity exponent $\alpha$")
    ax2.set_title("(b) Capacity hierarchy", loc="left", fontweight="bold", pad=5)

    # Panel (c): Dedicated zoom window on the width-8 vs TTSP separation
    ax3.axvline(naive_ttsp, color=MUTED, linestyle="--", linewidth=0.85, zorder=2)
    ax3.axvspan(ttsp_ub, 0.4234, ymin=0.05, ymax=0.35, color=TTSP, alpha=0.10, zorder=1)
    wbox = dict(facecolor="white", edgecolor="none", pad=0.8, alpha=0.92)
    # Row 0: TTSP rigidity ceiling (< 0.42170436)
    ax3.scatter([ttsp_ub], [0], color=TTSP, marker="<", s=40, zorder=4)
    ax3.text(ttsp_ub + 0.00008, 0.22, r"$< 0.42170436$", fontsize=7.2, color=TTSP, ha="left", va="bottom", bbox=wbox, zorder=5)
    ax3.text(0.42260, -0.05, "TTSP excluded", fontsize=6.6, color=TTSP, style="italic", ha="center", va="center", zorder=4)
    # Row 1: naive path bound 2*gamma_S
    ax3.scatter([naive_ttsp], [1], color=MUTED, marker="|", s=75, linewidths=1.4, zorder=4)
    ax3.text(naive_ttsp + 0.00008, 1.00, r"$2\gamma_{\mathcal{S}} \approx 0.422169$", fontsize=7.1, color=MUTED, ha="left", va="center", bbox=wbox, zorder=5)
    # Row 2: tw <= 8 constructive lower bound (>= 0.4230640031)
    ax3.scatter([w8_lb], [2], color=SHARED, marker=">", s=40, zorder=4)
    ax3.text(w8_lb - 0.00008, 2.22, r"$\geq 0.4230640031$", fontsize=7.2, color=SHARED, ha="right", va="bottom", bbox=wbox, zorder=5)

    # Strict separation bracket arrow
    ax3.annotate(
        "", xy=(w8_lb, 1.56), xytext=(ttsp_ub, 1.56),
        arrowprops=dict(arrowstyle="<->", color=OBS, lw=0.95),
    )
    ax3.text((ttsp_ub + w8_lb) * 0.5, 1.64, "strict gap", ha="center", va="bottom", fontsize=7.2, color=OBS, fontweight="bold", bbox=wbox, zorder=5)

    ax3.set_yticks([0, 1, 2])
    ax3.set_yticklabels(["TTSP\nceiling", r"$2\gamma_{\mathcal{S}}$", r"tw $\leq 8$" "\nLB"])
    ax3.set_ylim(-0.55, 2.85)
    ax3.set_xlim(0.42145, 0.42345)
    ax3.set_xticks([0.4217, 0.4222, 0.4231])
    ax3.set_xticklabels(["0.4217", "0.4222", "0.4231"])
    ax3.set_xlabel(r"Zoomed exponent $\alpha$")
    ax3.set_title("(c) Strict tw-8 separation", loc="left", fontweight="bold", pad=5)

    handles = [
        plt.Line2D([], [], color=INK, marker="D", linestyle="none", markersize=4.2, label="Exact"),
        plt.Line2D([], [], color=INK, marker=">", linestyle="none", markersize=4.4, label="Lower bound"),
        plt.Line2D([], [], color=INK, marker="<", linestyle="none", markersize=4.4, label="Upper bound"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.56, 0.995), ncol=3, frameon=False, handletextpad=0.3, columnspacing=1.2)

    save_all(fig, "fig05_capacity_hierarchy")


# =============================================================================
# FIG 6: Standard benchmarks (SP-EnvDP speedup + r=2 SUBSET-SUM completions & states)
# Canvas: 468 x 158 pt
# =============================================================================
def build_fig06() -> None:
    env_dir = V4 / "auditing_and_multideletion" / "envdp" / "results"

    # (a) Suite SP random TTSP paired Exact / SP-EnvDP time ratio
    sp_pairs: Dict[Tuple[int, str], Dict[str, float]] = defaultdict(dict)
    with (env_dir / "v3a_sp_raw.csv").open() as f:
        for row in csv.DictReader(f):
            if row["family"] == "TTSP" and row["status"] == "ok":
                sp_pairs[(int(row["parameter"]), row["graph_sha256"])][row["method"]] = float(row["kernel_ms"])
    ratios_by_v: Dict[int, List[float]] = defaultdict(list)
    for (v, _), d in sp_pairs.items():
        if "EnvDP-Exact" in d and "SP-EnvDP" in d:
            ratios_by_v[v].append(d["EnvDP-Exact"] / d["SP-EnvDP"])
    vs = sorted(ratios_by_v)

    # (b, c) Suite R2 r=2 SUBSET-SUM completions / 10 and peak local states
    stages = [4, 6, 8, 10, 12, 14, 16, 20]
    comp: Dict[Tuple[str, int], int] = defaultdict(int)
    states: Dict[Tuple[str, int], List[float]] = defaultdict(list)
    with (env_dir / "v3b_r2_raw.csv").open() as f:
        for row in csv.DictReader(f):
            if row["family"] != "SUBSET-SUM":
                continue
            st = int(row["parameter"])
            m = row["method"]
            if row["status"] == "ok":
                comp[(m, st)] += 1
                states[(m, st)].append(float(row["peak_states"]))

    fig = make_fig(468, 158)
    gs = GridSpec(2, 2, figure=fig, width_ratios=[1.0, 1.32], height_ratios=[0.92, 1.18],
                  left=0.085, right=0.985, bottom=0.20, top=0.80, wspace=0.24, hspace=0.14)
    ax_a = fig.add_subplot(gs[:, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 1], sharex=ax_b)
    for ax in (ax_a, ax_b, ax_c):
        clean_axes(ax)

    # Panel (a): Paired Exact / SP-EnvDP speedup
    meds, ylo, yhi = [], [], []
    for v in vs:
        q1, med, q3 = q1_med_q3(ratios_by_v[v])
        meds.append(med)
        ylo.append(med - q1)
        yhi.append(q3 - med)
    ax_a.axhline(1.0, color=MUTED, linestyle="--", linewidth=0.8)
    ax_a.errorbar(
        vs, meds, yerr=[ylo, yhi], color=TTSP, marker="o", linewidth=1.25,
        markersize=4.0, markerfacecolor=TTSP, markeredgecolor="white", markeredgewidth=0.4,
        elinewidth=0.85, capsize=2.0,
    )
    ax_a.set_xscale("log", base=2)
    ax_a.set_yscale("log")
    ax_a.set_xticks([32, 128, 512, 2048, 4096])
    ax_a.set_xticklabels(["32", "128", "512", "2k", "4k"])
    ax_a.set_ylim(0.8, 45)
    ax_a.set_yticks([1, 2, 5, 10, 20, 30])
    ax_a.set_yticklabels(["1", "2", "5", "10", "20", "30"])
    ax_a.set_xlabel("Random TTSP vertices $V$ (30 seeds)")
    ax_a.set_ylabel("Paired Exact / SP time ratio")
    ax_a.set_title("(a) $r=1$ TTSP speedup", loc="left", fontweight="bold", pad=5)
    ax_a.annotate(
        f"{meds[-1]:.1f}$\\times$", xy=(vs[-1], meds[-1]), xytext=(vs[-1] * 0.34, meds[-1] * 1.08),
        fontsize=7.6, fontweight="bold", color=TTSP,
        arrowprops=dict(arrowstyle="->", color=TTSP, lw=0.7),
    )

    # Panel (b): r=2 SUBSET-SUM completions out of 10
    m_cfg = [
        ("Exact",       DAG,  "o", "-",  True,  "Exact"),
        ("FPTAS(0.1)",  OBS,  "o", "--", False, r"FPTAS ($\varepsilon=0.10$)"),
        ("FPTAS(0.05)", SHARED, "s", ":", False, r"FPTAS ($\varepsilon=0.05$)"),
    ]
    x_idx = np.arange(len(stages))
    for m, col, mk, ls, filled, lbl in m_cfg:
        ys = [comp[(m, s)] for s in stages]
        ms = 5.0 if m == "FPTAS(0.1)" else (3.4 if m == "FPTAS(0.05)" else 4.0)
        ax_b.plot(
            x_idx, ys, color=col, marker=mk, linestyle=ls, linewidth=1.15,
            markersize=ms, markerfacecolor=col if filled else "none",
            markeredgewidth=1.0, label=lbl,
        )
    ax_b.set_ylim(-0.8, 11.4)
    ax_b.set_yticks([0, 5, 10])
    ax_b.set_ylabel("Done / 10")
    ax_b.tick_params(labelbottom=False)
    ax_b.set_title("(b) $r=2$ SUBSET-SUM completions", loc="left", fontweight="bold", pad=4)

    # Panel (c): Peak local hull states on completed runs (gaps at 0/10, single marker at 1/10)
    for m, col, mk, ls, filled, lbl in m_cfg:
        seg_x, seg_y, seg_lo, seg_hi = [], [], [], []
        single_x, single_y = [], []
        for idx, s in enumerate(stages):
            vals = states[(m, s)]
            if len(vals) == 0:
                if seg_x:
                    ax_c.errorbar(
                        seg_x, seg_y, yerr=[seg_lo, seg_hi], color=col, marker=mk, linestyle=ls,
                        linewidth=1.1, markersize=3.8, markerfacecolor=col if filled else "white",
                        markeredgewidth=0.95, elinewidth=0.75, capsize=1.6,
                    )
                    seg_x, seg_y, seg_lo, seg_hi = [], [], [], []
                continue
            if len(vals) == 1:
                if seg_x:
                    ax_c.errorbar(
                        seg_x, seg_y, yerr=[seg_lo, seg_hi], color=col, marker=mk, linestyle=ls,
                        linewidth=1.1, markersize=3.8, markerfacecolor=col if filled else "white",
                        markeredgewidth=0.95, elinewidth=0.75, capsize=1.6,
                    )
                    seg_x, seg_y, seg_lo, seg_hi = [], [], [], []
                single_x.append(idx)
                single_y.append(vals[0])
            else:
                q1, med, q3 = q1_med_q3(vals)
                seg_x.append(idx)
                seg_y.append(med)
                seg_lo.append(med - q1)
                seg_hi.append(q3 - med)
        if seg_x:
            ax_c.errorbar(
                seg_x, seg_y, yerr=[seg_lo, seg_hi], color=col, marker=mk, linestyle=ls,
                linewidth=1.1, markersize=3.8, markerfacecolor=col if filled else "white",
                markeredgewidth=0.95, elinewidth=0.75, capsize=1.6,
            )
        if single_x:
            ax_c.scatter(single_x, single_y, color=col, marker=mk, s=22, zorder=5)
            for sx, sy in zip(single_x, single_y):
                ax_c.text(sx, sy * 1.45, "1/10", fontsize=6.6, color=col, ha="center", va="bottom")

    ax_c.set_yscale("log", base=2)
    ax_c.set_ylim(2, 2.2e5)
    ax_c.set_yticks([4, 64, 1024, 16384])
    ax_c.set_yticklabels(["4", "64", "1k", "16k"])
    ax_c.set_xticks(x_idx)
    ax_c.set_xticklabels([str(s) for s in stages])
    ax_c.set_xlabel("SUBSET-SUM stages $n$ (30 s limit)")
    ax_c.set_ylabel("Peak states")
    ax_c.text(0.02, 0.87, "(c) Peak local hull states", transform=ax_c.transAxes, fontsize=8.0, fontweight="bold", color=INK)

    handles, labels = ax_b.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.71, 0.995), ncol=3, frameon=False, columnspacing=1.0, handlelength=1.8)
    save_all(fig, "fig06_standard_benchmarks")


# =============================================================================
# FIG 7: Sensor coverage & bypass density vs. exact route ambiguity (V=256)
# Canvas: 468 x 182 pt
# =============================================================================
def build_fig07() -> None:
    road_inst = V4 / "corridor_case_study" / "instances.csv"
    data: Dict[Tuple[str, float, float], Tuple[List[str], List[str]]] = defaultdict(lambda: ([], []))
    with road_inst.open() as f:
        for row in csv.DictReader(f):
            if int(row["V"]) == 256 and row["placement"] == "bernoulli":
                key = (row["family"], float(row["eta"]), float(row["theta"]))
                data[key][0].append(row["x1"])
                data[key][1].append(row["d111"])

    thetas = [0.2, 0.4, 0.6, 0.8]
    etas = [
        (0.0,  "o", "-",  r"$\eta = 0$ (no bypass)"),
        (0.15, "s", "--", r"$\eta = 0.15$"),
        (0.30, "^", ":",  r"$\eta = 0.30$"),
    ]
    offsets = {0.0: -0.015, 0.15: 0.0, 0.30: 0.015}

    fig = make_fig(468, 186)
    gs = GridSpec(2, 2, figure=fig, left=0.13, right=0.985, bottom=0.15, top=0.81, wspace=0.12, hspace=0.28)
    axes = [[fig.add_subplot(gs[r, c]) for c in range(2)] for r in range(2)]

    fam_meta = [("G1", DAG, "G1 arterial grid ($8 \\times 32$)"), ("G2", TTSP, "G2 highway corridor ($V = 256$)")]
    row_meta = [
        (0, "Exact $r=1$\n" + r"$\log_2 f_T(1)$", ("a", "b")),
        (1, "Exact $r=2$\n" + r"$\log_2 f_T^{(2)}(1,1,1)$", ("c", "d")),
    ]

    for r_idx, ylabel, letters in row_meta:
        row_ymin, row_ymax = 1e9, -1e9
        for c_idx, (fam, col, col_title) in enumerate(fam_meta):
            ax = axes[r_idx][c_idx]
            clean_axes(ax)
            for eta, mk, ls, elbl in etas:
                xs, meds, lo, hi = [], [], [], []
                for th in thetas:
                    vals = data[(fam, eta, th)][r_idx]
                    assert len(vals) == 20, f"Expected 20 instances for {(fam, eta, th)}"
                    q1, med, q3 = q1_med_q3_log2_ints(vals)
                    xs.append(th + offsets[eta])
                    meds.append(med)
                    lo.append(med - q1)
                    hi.append(q3 - med)
                    row_ymin = min(row_ymin, q1)
                    row_ymax = max(row_ymax, q3)
                ax.errorbar(
                    xs, meds, yerr=[lo, hi], color=col, marker=mk, linestyle=ls,
                    linewidth=1.1, markersize=3.7, markerfacecolor="white" if eta == 0.15 else col,
                    markeredgewidth=0.9, elinewidth=0.75, capsize=1.6,
                    label=elbl if (r_idx == 0 and c_idx == 0) else None,
                )
            ax.set_xticks(thetas)
            ax.set_xticklabels(["0.20", "0.40", "0.60", "0.80"])
            ax.set_xlim(0.13, 0.87)
            if r_idx == 0:
                ax.set_title(f"({letters[c_idx]}) {col_title}", loc="left", fontweight="bold", pad=4, color=INK)
                ax.tick_params(labelbottom=False)
            else:
                ax.set_title(f"({letters[c_idx]})", loc="left", fontweight="bold", pad=2, color=INK)
                ax.set_xlabel(r"Sensor deployment probability $\theta$")
            if c_idx == 0:
                ax.set_ylabel(ylabel)
            else:
                ax.tick_params(labelleft=False)
        pad = 0.08 * (row_ymax - row_ymin)
        for c_idx in range(2):
            axes[r_idx][c_idx].set_ylim(max(0.0, row_ymin - pad), row_ymax + pad)

    # Neutral shape legend at top for bypass fraction eta
    handles = [
        plt.Line2D([], [], color=INK, marker=mk, linestyle=ls, markersize=4.0,
                   markerfacecolor="white" if eta == 0.15 else INK, linewidth=1.1, label=lbl)
        for eta, mk, ls, lbl in etas
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.54, 0.99), ncol=3, frameon=False, columnspacing=1.5, handlelength=2.0)
    save_all(fig, "fig07_road_ambiguity")


# =============================================================================
# FIG 8: Road-network auditing scalability (r=1, r=2 ms) and A=1 GapDAG eligibility
# Canvas: 468 x 180 pt
# =============================================================================
def build_fig08() -> None:
    road_runs = V4 / "corridor_case_study" / "runs.csv"
    road_inst = V4 / "corridor_case_study" / "instances.csv"

    # (a, b, c): bernoulli, eta=0.15, theta=0.40, all 6 sizes V
    times: Dict[Tuple[str, str, int], List[float]] = defaultdict(list)
    with road_runs.open() as f:
        for row in csv.DictReader(f):
            if row["placement"] == "bernoulli" and float(row["eta"]) == 0.15 and float(row["theta"]) == 0.40 and row["status"] == "ok":
                times[(row["family"], row["method"], int(row["V"]))].append(float(row["kernel_ms"]))

    # (d): V=256, eta=0.15, bernoulli, A=1 fraction vs theta
    unit_counts: Dict[Tuple[str, float], List[int]] = defaultdict(list)
    with road_inst.open() as f:
        for row in csv.DictReader(f):
            if int(row["V"]) == 256 and float(row["eta"]) == 0.15 and row["placement"] == "bernoulli":
                unit_counts[(row["family"], float(row["theta"]))].append(int(row["unit"]))

    fig = make_fig(468, 194)
    gs = GridSpec(2, 2, figure=fig, left=0.105, right=0.985, bottom=0.145, top=0.80, wspace=0.27, hspace=0.50)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])
    for ax in (ax_a, ax_b, ax_c, ax_d):
        clean_axes(ax)

    def plot_curve(ax, fam: str, method: str, col: str, mk: str, ls: str, filled: bool, lbl: str | None = None):
        vs = sorted(v for (ff, mm, v) in times if ff == fam and mm == method)
        meds, lo, hi = [], [], []
        for v in vs:
            q1, med, q3 = q1_med_q3(times[(fam, method, v)])
            meds.append(med)
            lo.append(med - q1)
            hi.append(q3 - med)
        ax.errorbar(
            vs, meds, yerr=[lo, hi], color=col, marker=mk, linestyle=ls,
            linewidth=1.15, markersize=3.7, markerfacecolor=col if filled else "white",
            markeredgewidth=0.9, elinewidth=0.75, capsize=1.5, label=lbl,
        )

    # Panel (a): G1 r=1 kernel time
    plot_curve(ax_a, "G1", "Exact1", DAG, "o", "-", True)
    plot_curve(ax_a, "G1", "F1_10",  DAG, "o", "--", False)
    ax_a.set_title("(a) G1 grid, $r=1$ auditing", loc="left", fontweight="bold", pad=4)

    # Panel (b): G2 r=1 kernel time (including SP-EnvDP) — G2 triangles match panel (d)
    plot_curve(ax_b, "G2", "Exact1", TTSP, "^", "-", True)
    plot_curve(ax_b, "G2", "F1_10",  TTSP, "^", "--", False)
    plot_curve(ax_b, "G2", "SP",     TTSP, "s", "-", True)
    ax_b.set_title("(b) G2 corridor, $r=1$ auditing (vs. $V$)", loc="left", fontweight="bold", pad=4)

    # Panel (c): G1 & G2 r=2 kernel time (G1 circles vs G2 triangles for color-independent reading)
    plot_curve(ax_c, "G1", "Exact2", DAG,  "o", "-", True)
    plot_curve(ax_c, "G1", "F2_10",  DAG,  "o", "--", False)
    plot_curve(ax_c, "G2", "Exact2", TTSP, "^", "-", True)
    plot_curve(ax_c, "G2", "F2_10",  TTSP, "^", "--", False)
    ax_c.set_title("(c) Both networks, $r=2$ auditing", loc="left", fontweight="bold", pad=4)

    # Shared log-log formatting for (a, b, c) with unified y-range [0.03, 500] ms
    for ax in (ax_a, ax_b, ax_c):
        ax.set_xscale("log", base=2)
        ax.set_yscale("log")
        ax.set_xlim(50, 2600)
        ax.set_ylim(0.03, 550)
        ax.set_xticks([64, 128, 256, 512, 1024, 2048])
        ax.set_xticklabels(["64", "128", "256", "512", "1k", "2k"])
        ax.set_yticks([0.1, 1, 10, 100])
        ax.set_yticklabels(["0.1", "1", "10", "100"])
    ax_a.set_ylabel("Kernel time (ms)")
    ax_a.tick_params(labelbottom=False)
    ax_c.set_ylabel("Kernel time (ms)")
    ax_c.set_xlabel("Network vertices $V$ (G1 uses 132 at 2nd tick)")
    ax_b.tick_params(labelleft=False)

    # Panel (d): Unit multiplicity A=1 (GapDAG eligibility) fraction vs theta at V=256, eta=0.15
    thetas = [0.2, 0.4, 0.6, 0.8]
    for fam, col, mk, lbl in [("G1", DAG, "o", "G1 grid"), ("G2", TTSP, "^", "G2 corridor")]:
        fracs = []
        for th in thetas:
            arr = unit_counts[(fam, th)]
            assert len(arr) == 20
            fracs.append(sum(arr) / len(arr))
        ax_d.plot(thetas, fracs, color=col, marker=mk, linewidth=1.25, markersize=4.2,
                  markerfacecolor=col, markeredgecolor="white", markeredgewidth=0.4, label=lbl)
        for th, fr in zip(thetas, fracs):
            if fr > 0:
                if fam == "G2":
                    dx, dy = (0.0, 0.08)
                else:
                    dx, dy = (-0.015, -0.17)
                ax_d.text(th + dx, max(0.04, min(0.97, fr + dy)), f"{int(round(fr*20))}/20",
                          fontsize=6.8, color=col, ha="center")
    ax_d.legend(frameon=False, loc="upper left", fontsize=6.9, handlelength=1.4, borderaxespad=0.3)
    ax_d.set_xticks(thetas)
    ax_d.set_xticklabels(["0.20", "0.40", "0.60", "0.80"])
    ax_d.set_xlim(0.14, 0.86)
    ax_d.set_ylim(-0.06, 1.12)
    ax_d.set_yticks([0.0, 0.5, 1.0])
    ax_d.set_xlabel(r"Sensor deployment probability $\theta$ ($V=256$)")
    ax_d.set_ylabel(r"$A=1$ fraction (GapDAG)")
    ax_d.set_title(r"(d) Unit-multiplicity eligibility ($\eta=0.15$)", loc="left", fontweight="bold", pad=4)

    # Unified figure-level legend
    handles = [
        plt.Line2D([], [], color=DAG, marker="o", linestyle="-", markersize=4.0, label="G1 Exact"),
        plt.Line2D([], [], color=DAG, marker="o", linestyle="--", markersize=4.0, markerfacecolor="white", label=r"G1 FPTAS (0.10)"),
        plt.Line2D([], [], color=TTSP, marker="^", linestyle="-", markersize=4.2, label="G2 Exact"),
        plt.Line2D([], [], color=TTSP, marker="^", linestyle="--", markersize=4.2, markerfacecolor="white", label=r"G2 FPTAS (0.10)"),
        plt.Line2D([], [], color=TTSP, marker="s", linestyle="-", markersize=4.0, label="G2 SP-EnvDP"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.53, 0.995), ncol=5, frameon=False,
               columnspacing=0.85, handlelength=1.6, handletextpad=0.35, fontsize=7.1)
    save_all(fig, "fig08_road_scalability")


# =============================================================================
# SF2: Radix vs. row-group log-ratio phase heatmap across (m, ell)
# Canvas: 456 x 186 pt
# =============================================================================
def build_sf02() -> None:
    syn_dir = V4 / "synthesis_and_treewidth" / "synthesis" / "results"
    ratios: Dict[Tuple[int, int], List[float]] = defaultdict(list)
    with (syn_dir / "sharing_pairs.csv").open() as f:
        for row in csv.DictReader(f):
            fr = Fraction(row["radix_over_group"])
            ratios[(int(row["m"]), int(row["ell"]))].append(float(fr))

    ms = [4, 8, 16, 32, 64, 128, 256]
    ells = [4, 8, 12, 16, 24, 32, 48, 64, 96, 128]
    grid = np.full((len(ells), len(ms)), np.nan)
    for r, ell in enumerate(ells):
        for c, m in enumerate(ms):
            if (m, ell) in ratios:
                med_ratio = float(np.median(ratios[(m, ell)]))
                grid[r, c] = math.log2(med_ratio)

    vmax = float(np.nanmax(np.abs(grid)))
    vmax = math.ceil(vmax * 10.0) / 10.0
    cmap = mcolors.LinearSegmentedColormap.from_list("amc_div", [DAG, "#FFFFFF", OBS])
    norm = mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)

    fig = make_fig(456, 186)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.0, 0.045], left=0.11, right=0.86, bottom=0.19, top=0.88, wspace=0.05)
    ax = fig.add_subplot(gs[0, 0])
    cax = fig.add_subplot(gs[0, 1])

    im = ax.imshow(grid, cmap=cmap, norm=norm, aspect="auto", origin="lower")
    ax.grid(False)
    ax.set_xticks(range(len(ms)))
    ax.set_xticklabels([str(m) for m in ms])
    ax.set_yticks(range(len(ells)))
    ax.set_yticklabels([str(e) for e in ells])
    ax.set_xlabel("Piece count $m$")
    ax.set_ylabel(r"Coefficient bit length $\ell$")
    ax.set_title(r"$\log_2[\mathrm{median}(B_{\mathrm{radix}} / B_{\mathrm{group}})]$ across feasible $(m, \ell)$ cells",
                 loc="left", fontweight="bold", pad=5)

    # White cell borders and high-contrast ink annotations
    min_wcag = 99.0
    for r in range(len(ells)):
        for c in range(len(ms)):
            val = grid[r, c]
            rect = mpatches.Rectangle((c - 0.5, r - 0.5), 1, 1, facecolor="none", edgecolor="white", linewidth=0.9)
            ax.add_patch(rect)
            if math.isnan(val):
                hat = mpatches.Rectangle((c - 0.5, r - 0.5), 1, 1, facecolor="#F2F3F5", edgecolor="white",
                                         hatch="////", linewidth=0.8)
                ax.add_patch(hat)
            else:
                rgba = cmap(norm(val))
                bg_hex = mcolors.to_hex(rgba)
                c_dark = wcag_contrast(bg_hex, "#000000")
                c_light = wcag_contrast(bg_hex, "#FFFFFF")
                fg = "#000000" if c_dark >= c_light else "#FFFFFF"
                min_wcag = min(min_wcag, max(c_dark, c_light))
                txt = f"{val:+.2f}" if abs(val) >= 0.005 else "0.00"
                if (ms[c], ells[r]) == (32, 32):
                    txt += "*"
                ax.text(c, r, txt, ha="center", va="center", fontsize=6.8, color=fg)

    cb = fig.colorbar(im, cax=cax)
    cb.outline.set_linewidth(0.6)
    cb.ax.tick_params(labelsize=7.3)
    cb.set_label(r"$\leftarrow$ Radix smaller  |  Row-group smaller $\rightarrow$", fontsize=7.4)

    # Infeasible hatch swatch and mixed-cell legend in bottom margin
    hat_patch = mpatches.Patch(facecolor="#F2F3F5", edgecolor=MUTED, hatch="////", label="Infeasible cell")
    mix_handle = plt.Line2D([], [], linestyle="none", marker=None, label="* Mixed cell (32, 32): both win")
    ax.legend(handles=[hat_patch, mix_handle], loc="upper left", bbox_to_anchor=(0.0, -0.155), ncol=2, frameon=False, fontsize=7.0)

    print(f"SF2 minimum WCAG contrast across 60 feasible cells: {min_wcag:.2f}:1")
    save_all(fig, "sf02_radix_group_heatmap")


# =============================================================================
# SF3: Finite-rank r=2,3 crossovers and fixed-radius large-rank limit r^r/r!
# Canvas: 468 x 158 pt
# =============================================================================
def build_sf03() -> None:
    def p_r(r: int, b: int) -> int:
        q, t = divmod(b, r)
        return ((q + 1) ** (r - t)) * ((q + 2) ** t)

    bs = list(range(0, 11))
    h0_2 = [p_r(2, b) for b in bs]
    hf_2 = [0 if b == 0 else max(math.comb(b, 2), p_r(2, b - 1)) for b in bs]

    # Cross-check against archived rank 1..10 exact circuit records!
    cir_dir = V4 / "certificates" / "round2_probeA_general_r"
    h0_3 = [p_r(3, b) for b in bs]
    hf_3 = [0]
    for b in range(1, 11):
        rec = json.loads((cir_dir / f"full_{b}.json").read_text())
        val = max(math.comb(b, 3), p_r(3, b - 1))
        assert int(rec["max"]) == val, f"Mismatch at b={b}: {rec['max']} != {val}"
        hf_3.append(val)

    rs = [1, 2, 3, 4, 5, 6]
    lims = [(r ** r) / math.factorial(r) for r in rs]

    fig = make_fig(468, 158)
    gs = GridSpec(1, 3, figure=fig, width_ratios=[1.02, 1.02, 0.96], left=0.085, right=0.985, bottom=0.22, top=0.77, wspace=0.39)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])
    for ax in (ax1, ax2, ax3):
        clean_axes(ax)

    # Panel (a): r=2
    ax1.plot(bs, h0_2, color=MUTED, linestyle="--", marker="o", markersize=3.6, markerfacecolor="white", linewidth=1.1, label=r"Zero layer $H_0^{(r)}(b)$")
    ax1.plot(bs, hf_2, color=INK, linestyle="-", marker="s", markersize=3.6, markerfacecolor=INK, linewidth=1.2, label=r"Full word $H_F^{(r)}(b)$")
    ax1.axvline(4, color=GRID, linestyle=":", linewidth=0.9)
    ax1.annotate("$b=4$:\nboth = 6", xy=(4, 6), xytext=(0.7, 16), fontsize=6.9, color=MUTED,
                 arrowprops=dict(arrowstyle="->", color=MUTED, lw=0.65))
    ax1.annotate("21 > 20\n($b=7$)", xy=(7, 21), xytext=(2.8, 33), fontsize=7.1, fontweight="bold", color=OBS,
                 arrowprops=dict(arrowstyle="->", color=OBS, lw=0.75))
    ax1.scatter([7], [21], color=OBS, marker="s", s=26, zorder=5)
    ax1.set_xticks([0, 2, 4, 6, 8, 10])
    ax1.set_xlabel("Cycle rank $b$")
    ax1.set_ylabel("Exact capacity")
    ax1.set_title("(a) Radius $r = 2$", loc="left", fontweight="bold", pad=5)

    # Panel (b): r=3
    ax2.plot(bs, h0_3, color=MUTED, linestyle="--", marker="o", markersize=3.6, markerfacecolor="white", linewidth=1.1)
    ax2.plot(bs, hf_3, color=INK, linestyle="-", marker="s", markersize=3.6, markerfacecolor=INK, linewidth=1.2)
    ax2.annotate("spine\n$b=6$", xy=(6, 20), xytext=(1.3, 45), fontsize=7.0, color=MUTED,
                 arrowprops=dict(arrowstyle="->", color=MUTED, lw=0.65))
    ax2.annotate("56 > 48\n($b=8$)", xy=(8, 56), xytext=(2.6, 90), fontsize=7.1, fontweight="bold", color=OBS,
                 arrowprops=dict(arrowstyle="->", color=OBS, lw=0.75))
    ax2.scatter([8], [56], color=OBS, marker="s", s=26, zorder=5)
    ax2.set_xticks([0, 2, 4, 6, 8, 10])
    ax2.set_xlabel("Cycle rank $b$")
    ax2.set_title("(b) Radius $r = 3$", loc="left", fontweight="bold", pad=5)

    # Panel (c): Limiting full-word advantage r^r / r!
    ax3.plot(rs, lims, color=SHARED, linestyle="-", marker="D", markersize=4.0, markerfacecolor=SHARED, linewidth=1.2)
    for r, lv in zip(rs, lims):
        lbl = f"{lv:g}" if r <= 3 else f"{lv:.1f}"
        ax3.text(r, lv * 1.28, lbl, ha="center", va="bottom", fontsize=6.9, color=SHARED)
    ax3.set_yscale("log")
    ax3.set_ylim(0.7, 160)
    ax3.set_xlim(0.6, 6.4)
    ax3.set_xticks(rs)
    ax3.set_xlabel("Fixed radius $r$")
    ax3.set_ylabel(r"$\lim_{b\to\infty} H_F^{(r)}/H_0^{(r)}$")
    ax3.set_title("(c) Large-rank limit $r^r/r!$", loc="left", fontweight="bold", pad=5)

    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.36, 0.995), ncol=2, frameon=False, columnspacing=1.5)
    save_all(fig, "sf03_multideletion_inversion")


def main() -> None:
    build_fig03()
    build_fig05()
    build_fig06()
    build_fig07()
    build_fig08()
    build_sf02()
    build_sf03()


if __name__ == "__main__":
    main()

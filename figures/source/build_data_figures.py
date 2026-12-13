#!/usr/bin/env python3
"""Build nine vector figures from recorded data, certificates and exact formulas."""
import csv
import math
import os
from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path
from statistics import median

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
import numpy as np

BASE = Path(__file__).resolve().parents[2]
LOCAL = BASE.parent / "code" / "deletion-responses-dag"
ROOT = Path(os.getenv("ARTIFACT_DIR", BASE if (BASE / "corridor_case_study").is_dir() else LOCAL))
ANALYSIS = Path(os.getenv("ANALYSIS_DIR", (BASE if (BASE / "analysis").is_dir() else LOCAL) / "analysis"))
OUT = Path(os.getenv("FIG_OUT_DIR", Path(__file__).resolve().parents[1] / "assets"))
TW = ROOT / "synthesis_and_treewidth/treewidth/results"
ENV = ROOT / "auditing_and_multideletion/envdp/results"
ROAD = ROOT / "corridor_case_study"
OUT.mkdir(parents=True, exist_ok=True)
INK, SLATE, LIGHT, GRID = "#172B43", "#475F76", "#B4C3D0", "#D9E3EA"
BLUE, RED, TEAL, PURPLE = "#245DA6", "#B34222", "#00736A", "#724397"
ICE, PEACH, MIST = "#E3EFFC", "#FCE7D9", "#EFF3F7"
# colour, shape, line style, fill
STYLES = [(BLUE, "o", "-", True), (RED, "^", "--", False),
          (TEAL, "D", "-.", True), (PURPLE, "s", ":", False)]
FONTS = {f.name for f in font_manager.fontManager.ttflist}
SANS = next(f for f in ("Arial", "Liberation Sans", "DejaVu Sans") if f in FONTS)
mpl.rcParams.update({
    "font.family": SANS, "font.size": 8.3, "mathtext.fontset": "stix",
    "mathtext.default": "it", "pdf.fonttype": 42, "ps.fonttype": 42,
    "svg.fonttype": "none", "svg.hashsalt": "deletion-responses-dag",
    "axes.labelsize": 8.8, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": SLATE, "ytick.color": SLATE, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "xtick.major.pad": 2.4, "ytick.major.pad": 2.4, "xtick.major.width": .6, "ytick.major.width": .6,
    "xtick.major.size": 2.4, "ytick.major.size": 2.4, "axes.labelpad": 2.5,
    "axes.spines.right": False, "axes.spines.top": False, "axes.linewidth": .65,
    "axes.edgecolor": SLATE, "axes.axisbelow": True, "lines.linewidth": 1.15,
    "lines.markersize": 4, "lines.markeredgewidth": 1, "grid.color": GRID, "grid.linewidth": .45,
    "legend.fontsize": 8.15, "legend.frameon": False, "legend.borderpad": 0,
    "legend.handletextpad": .42, "legend.columnspacing": 1, "legend.handlelength": 1.65,
    "legend.borderaxespad": 0, "hatch.linewidth": .55, "savefig.dpi": 300,
})
W = 468


def records(path):
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)


def canvas(h):
    return plt.figure(figsize=(W/72, h/72))


def axis(fig, x, y, width, height, grid="y"):
    h = fig.get_figheight()*72
    a = fig.add_axes([x/W, 1-(y+height)/h, width/W, height/h])
    if grid:
        a.grid(axis=grid)
    return a


def note(fig, x, y, label, size=8.3, color=INK, bold=False, ha="left", **kw):
    return fig.text(x/W, 1-y/(fig.get_figheight()*72), label, fontsize=size, color=color,
                    fontweight="bold" if bold else "normal", va="center", ha=ha, **kw)


def title(fig, x, y, letter, name):
    note(fig, x, y, letter, 10, bold=True)
    note(fig, x+14, y, name, 9.25, bold=True)


def save(fig, stem):
    fig.canvas.draw()
    box = fig.get_tightbbox(fig.canvas.get_renderer())
    assert min(box.x0, box.y0, fig.get_figwidth()-box.x1, fig.get_figheight()-box.y1) > -.015, (stem, box)
    fig.savefig(OUT/(stem+".pdf"), metadata={"CreationDate": None, "ModDate": None, "Title": stem})
    svg = OUT/(stem+".svg")
    fig.savefig(svg, metadata={"Date": None, "Title": stem})
    # Matplotlib leaves spaces before line breaks in multiline path data.
    lines = svg.read_text(encoding="utf8").splitlines()
    svg.write_text("\n".join(line.rstrip() for line in lines)+"\n", encoding="utf8")
    plt.close(fig)
    print(stem)


def key(i):
    color, shape, style, fill = STYLES[i]
    return dict(color=color, marker=shape, ls=style, mfc=color if fill else "white")


def trend(a, xs, groups, style=0, label="", fun=None, band=True, **kw):
    q = np.array([np.quantile(group, [.25,.5,.75]) for group in groups]).T
    lo, mid, hi = fun(q) if fun is not None else q
    if band:
        a.fill_between(xs, lo, hi, facecolor=STYLES[style][0], alpha=.16, lw=0)
    a.plot(xs, mid, label=label, **key(style), **kw)


def log_ticks(a, axis_name, ticks, labels=None):
    getattr(a, "set_"+axis_name+"scale")("log")
    axis_obj = getattr(a, axis_name+"axis")
    axis_obj.set_minor_locator(NullLocator())
    getattr(a, "set_"+axis_name+"ticks")(ticks, ticks if labels is None else labels)


def hline(a, val=1):
    a.axhline(val, lw=.8, color=SLATE, ls=(0, (3, 2)), zorder=1)


def compilation():
    kernels = defaultdict(dict)
    for r in records(ENV/"v3a_sp_raw.csv"):
        if r["family"] == "TTSP":
            assert r["status"] == "ok"
            kernels[int(r["V"]), r["replicate"], r["graph_sha256"]][r["method"]] = float(r["kernel_ms"])
    times = defaultdict(list)
    for (n, _, _), t in kernels.items():
        times[n].append(t["EnvDP-Exact"]/t["SP-EnvDP"])
    assert len(times) == 8 and all(len(x)==30 for x in times.values())
    peaks = defaultdict(list)
    tests = defaultdict(int)
    for r in records(ENV/"v3b_r2_raw.csv"):
        if r["family"] == "SUBSET-SUM":
            idx = int(r["parameter"]), r["method"]
            tests[idx] += 1
            if r["status"] == "ok":
                peaks[idx].append(int(r["peak_states"]))
            else:
                assert r["method"] == "Exact" and r["status"] == "timeout"
    ns = sorted({n for n, method in tests})
    assert len(tests)==24 and set(tests.values())=={10} and len(ns)==8
    fig = canvas(165)
    title(fig, 3, 8, "a", "One deletion on TTSP networks")
    title(fig, 213, 8, "b", "Two deletions on subset-sum networks")
    a = axis(fig, 35, 27, 152, 106)
    b = axis(fig, 253, 31, 208, 26, None)
    c = axis(fig, 253, 74, 208, 59)
    vs = sorted(times)
    hline(a)
    trend(a, vs, [times[n] for n in vs], 2)
    log_ticks(a, "x", [32, 128, 512, 4096])
    a.set(xlabel=r"Vertices  $V$", ylabel="Kernel time ratio   Exact / SP", ylim=(0,None))
    a.text(.04, .95, "Median and Q1–Q3", va="top", transform=a.transAxes, fontsize=8.1)
    x = np.arange(len(ns))
    count = np.array([len(peaks[n, "Exact"]) for n in ns])
    assert sum(10-count)==38
    b.bar(x, count, .69, color=BLUE, label="Exact completed")
    b.bar(x, 10-count, .69, bottom=count, facecolor=MIST, hatch="////", ec=SLATE, lw=.45, label="Timeout")
    b.set(ylim=(0,10), yticks=[0,5,10], xticks=[], ylabel="Runs")
    b.legend(ncol=2, loc="lower center", bbox_to_anchor=(.5,1.14))
    for i, method, offset in [(0,"Exact",0), (1,"FPTAS(0.1)",-.12), (3,"FPTAS(0.05)",.12)]:
        valid = [j for j,n in enumerate(ns) if peaks[n,method]]
        groups = [peaks[ns[j],method] for j in valid]
        assert all(len(set(g))==1 for g in groups)
        label = ["Exact",r"$\epsilon=0.10$","",r"$\epsilon=0.05$"][i]
        trend(c, np.array(valid)+offset, groups, i, label, band=False, ms=3.6)
    c.set_yscale("log")
    c.set(ylim=(1.8,36000), yticks=[10,100,1000,10000], xticks=x,
          xticklabels=ns, xlabel="Stages", ylabel="Peak states")
    c.legend(ncol=3, loc="lower center", bbox_to_anchor=(.5,1.06), handlelength=1.35)
    for ax in (b,c):
        ax.set_xlim(-.6,7.6)
    save(fig, "fig03_compilation")


def budget():
    draws = defaultdict(list)
    for r in records(TW/"v3c_tw_random_raw.csv"):
        w = int(r["tw_ub"])
        assert w == min(int(r["explicit_tw_ub"]), int(r["minfill_tw_ub"]))
        draws[int(r["m"]), int(r["s"])].append((w, int(r["B"])))
    general = {r["target_sha256"]:int(r["B"]) for r in records(TW/"v3c_tw_explicit.csv")
               if r["s"]=="1" and r["response_match"]=="1"}
    special = {(r["family"], int(r["m"])):int(r["B"])/general[r["target_sha256"]]
               for r in records(TW/"v3c_tw_collapse.csv") if r["response_match"]=="1"}
    assert len(draws)==26 and all(len(g)==10 for g in draws.values()) and len(special)==16
    fig = canvas(154)
    title(fig, 3, 8, "a", "Block size and elimination width")
    title(fig, 242, 8, "b", "Specialized constructions")
    a = axis(fig, 39, 37, 183, 86)
    b = axis(fig, 278, 37, 182, 86)
    ms = sorted({m for m,s in draws})
    for i, m in enumerate(ms):
        cells = [draws[idx] for idx in sorted(draws) if idx[0]==m]
        xs = [median(w for w,B in group) for group in cells]
        trend(a, xs, [[B for w,B in group] for group in cells], i, rf"$m={m}$", band=False)
    log_ticks(a, "x", [4,8,16,32,64,128])
    a.set(yscale="log", xlabel="Treewidth upper bound", ylabel=r"Budget  $V+E$",
          ylim=(420,192000), xlim=(2.45,175))
    a.yaxis.set_minor_locator(NullLocator())
    a.text(4.65,111000, r"$s=1$", va="bottom", color=PURPLE)
    a.annotate(r"$s=128$", xy=(xs[-1],median(B for w,B in cells[-1])),
               xytext=(149,1720), color=PURPLE,
               ha="right", va="center", arrowprops=dict(arrowstyle="-", color=PURPLE,
               shrinkB=3.8, lw=.75, connectionstyle="angle,angleA=0,angleB=90,rad=0"))
    labels = [("zero","Zero"),("square","Square"),("rotation","Rotation"),("sha256","SHA-256")]
    for i,(family, label) in enumerate(labels):
        b.plot(np.arange(4)+[0,-.047,.047,0][i], [special[family,m] for m in ms], label=label, **key(i))
    hline(b)
    b.set(xticks=range(4), xticklabels=ms, xlabel=r"Pieces  $m$", ylabel=r"Budget relative to $s=1$",
          ylim=(.18, max(special.values())+.12))
    for a1 in (a, b):
        a1.legend(loc="lower center", bbox_to_anchor=(.5,1.085), ncol=4,
                  columnspacing=.78, handlelength=1.3, handletextpad=.36)
    save(fig, "fig04_budget")


def rates():
    import json
    certs = json.loads((ROOT/"certificates/round2_probeB_ttsp_hierarchy/bounded_verify.json").read_text())
    gamma = math.log2(5)/11
    full = math.log2(5)/10
    cert = {}
    for r in certs:
        if r["q"] == 9 and r["width"] in (8,10):
            v = 2*float(r["entropy"])/(10*r["q"]+2*float(r["mean_taps"])+2*float(r["mean_collision"]))
            assert abs(v-float(r["rate"])) < 1e-14
            cert[r["width"]] = math.floor(1e10*v)/1e10
    # Bounds rounded towards the weaker side. See Theorem 19 and Supplement E.
    cap = .42170436
    assert (2-.0022)*gamma < cap < 2*gamma < cert[8] < cert[10]
    fig = canvas(145)
    title(fig, 3, 8, "a", "Path rate")
    title(fig, 147, 8, "b", "Prefix capacity")
    title(fig, 311, 8, "c", "Separation near " + r"$2\gamma_{\mathcal{S}}$")
    a = axis(fig, 41, 23, 85, 88, "x")
    b = axis(fig, 151, 23, 137, 88, "x")
    c = axis(fig, 350, 23, 110, 88, None)
    classes = ["TTSP", "Planar", "tw ≤ 8", "tw ≤ 10", "DAG"]
    for ax, labels, limits in [(a,classes,(.206,.237)), (b,[""]*5,(.315,.479)),
                               (c,["TTSP",r"$2\gamma_{\mathcal{S}}$","tw ≤ 8"],(.4214,.4234))]:
        ax.set(yticks=range(len(labels)), yticklabels=labels, ylim=(len(labels)-.5,-.5), xlim=limits)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y",length=0)
        for i in range(0,len(labels),2):
            ax.axhspan(i-.48,i+.48,fc=MIST,ec="none",zorder=-1)
    a.set_xticks([.21,.22,.23])
    b.set_xticks([.32,.36,.40,.44,.48])
    c.set_xticks([.4215,.42225,.423],["0.4215","0.42225","0.4230"])
    for i in range(5):
        a.plot(gamma if not i else full,i,"D",ms=5,c=BLUE)
    def bound(ax, x, y, right):
        d = np.ptp(ax.get_xlim())*.127 * (1 if right else -1)
        col = TEAL if right else RED
        ax.plot(x,y,marker="|",c=col,ms=7,mew=1.2)
        ax.annotate("", (x+d,y), (x,y),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.2, shrinkA=0, shrinkB=0))
    for i,x in enumerate([.3289303997,.3825422658,cert[8],cert[10]]):
        bound(b,x,i,True)
    bound(b,cap,0,False)
    b.plot(2*full,4,"D",ms=5,c=BLUE)
    c.axvline(2*gamma,color=SLATE,lw=.8,ls="--",zorder=1)
    c.plot(2*gamma,1,"D",ms=4,c=SLATE)
    bound(c,cap,0,False)
    bound(c,cert[8],2,True)
    for x,y,s,col,ha in [(.42180,0,"< 0.42170436",RED,"left"), (.42297,2,"≥ 0.4230640031",TEAL,"right")]:
        c.text(x,y,s,va="center",ha=ha,c=col,fontsize=8.3,bbox=dict(fc=MIST,ec="none",pad=1.7))
    note(fig, W/2, 137, "Bits per unit of vertex-plus-edge budget", 8.7, ha="center")
    save(fig,"fig06_rates")


def swarm(xs, scale, pitch=1.90):
    """Greedy circle packing at the measured abscissae, in print points."""
    def pack(order):
        placed = []
        for value in order:
            x = value * scale
            options = [0]
            for u, v in placed:
                if abs(x-u) < pitch:
                    gap = math.sqrt(pitch**2-(x-u)**2)
                    options.extend([v-gap, v+gap])
            y = min((t for t in options
                     if all((x-u)**2+(t-v)**2 >= pitch**2-1e-9 for u,v in placed)),
                    key=lambda t: (abs(t),t))
            placed.append((x,y))
        return np.array([y for x,y in placed])
    ys = min((pack(xs),pack(xs[::-1])[::-1]), key=np.ptp)
    assert np.ptp(ys) <= 14.6
    return ys-(ys.min()+ys.max())/2


def layouts():
    values = defaultdict(list)
    correct = defaultdict(dict)
    for r in records(ANALYSIS/"pairs.csv"):
        if r["eta"]=="0.15":
            values[r["family"],int(r["V"])].append(math.log2(int(r["one_priority"])/int(r["one_uniform"])))
    for r in records(ANALYSIS/"corridors.csv"):
        if r["eta"]=="0.15":
            ok = int(r["sensors"]) >= int(r["threshold"])
            assert ok == int(r["feasible"])
            correct[int(r["V"])][r["rep"]] = int(ok)
    assert len(values)==12 and all(len(v)==20 for v in values.values())
    fig = canvas(186)
    title(fig, 3, 8, "a", "G1   Arterial grids")
    title(fig, 197, 8, "b", "G2   Serial corridors")
    note(fig, 441, 8, "Feasible", 8.7, bold=True, ha="center")
    for j, (fam, lim, ticks) in enumerate([("G1",(-4,23),[-4,0,4,8,12,16,20]),
                                             ("G2",(-5,90),[0,20,40,60,80])]):
        a = axis(fig, 35+194*j, 22, 148 if not j else 182, 132, None)
        color = BLUE if not j else TEAL
        vs = sorted(n for f,n in values if f==fam)
        a.set(xlim=lim, ylim=(5.5,-.5), yticks=range(6), yticklabels=[f"{n:,}" for n in vs],
              xticks=ticks, xlabel=r"$\log_2$  (priority / uniform)")
        a.tick_params(axis="y",length=0)
        a.spines["left"].set_visible(False)
        a.axvline(0,ls=(0,(3,2)),lw=.8,c=INK,zorder=1)
        for i,n in enumerate(vs):
            xs = sorted(values[fam,n])
            if i%2==0:
                a.axhspan(i-.49,i+.49,fc=MIST,ec="none",zorder=-1)
            dx = a.bbox.width*72/fig.dpi/np.ptp(lim)
            dy = swarm(xs,dx)
            a.scatter(xs,i-.119+dy/22,edgecolors="white",c=color,s=2.92,lw=.12,zorder=2)
            l,m,u = np.quantile(xs,[.25,.5,.75])
            a.plot([l,u],[i+.357]*2,lw=1.9,color=color,solid_capstyle="butt")
            a.plot(m,i+.357,marker="|",ms=4.3,c=INK,mew=.80)
            if j:
                assert len(correct[n])==20
                note(fig,441,33+i*22,f"{sum(correct[n].values())} / 20",8.6,TEAL,True,"center")
    save(fig,"fig08_layouts")


def intervals():
    def ident(r):
        return (r["family"],int(r["V"]),Q(r["eta"]),int(r["rep"]))
    fixed = {ident(r):tuple(Q(int(r[m+"_priority"]),int(r[m+"_uniform"])) for m in ("two","weighted"))
             for r in records(ANALYSIS/"pairs.csv")}
    groups = defaultdict(dict)
    for r in records(ANALYSIS/"continuations.csv"):
        family,n,eta,rep = ident(r)
        if (family,n,r["r"])!=("G1",132,"2"):
            continue
        lo,hi = Q(r["lower"]),Q(r["upper"])
        h,w = fixed[ident(r)]
        assert lo <= min(h,w) <= max(h,w) <= hi
        groups[eta][rep] = (lo,hi,h,w)
    assert len(groups)==3 and all(set(g)==set(range(20)) for g in groups.values())
    fig = canvas(224)
    for j,eta in enumerate(sorted(groups)):
        x0 = 25+151*j
        a = axis(fig,x0,36,130,151,"y")
        title(fig,x0-3,8,"abc"[j],rf"$\eta = {float(eta):.2f}$")
        series = groups[eta]
        rev = sum(l<1<u for l,u,h,w in series.values())
        note(fig, x0+128, 8, f"{rev} of 20", 8.8, BLUE, True,"right")
        a.set(xlim=(-3.2,3.4),ylim=(19.65,-.65),yticks=range(20),xticks=[-3,-2,-1,0,1,2,3],
              xticklabels=["⅛","¼","½","1","2","4","8"])
        a.set_yticklabels([str(i+1) for i in range(20)] if not j else [""]*20)
        a.tick_params(axis="y",labelsize=7.55,length=0,pad=4)
        a.spines["left"].set_visible(False)
        a.grid(axis="y",lw=.26,alpha=.78)
        a.axvline(0,color=INK,lw=.85,ls=(0,(3,2)),zorder=1)
        for i in range(20):
            low,high,h,w = series[i]
            flips = low<1<high
            col = BLUE if flips else "#748696"
            lo,hi,p,q = map(math.log2,[low,high,h,w])
            a.plot([lo,hi],[i,i],lw=1.15 if flips else .7,color=col,ls="-" if flips else "--",
                   marker="|",ms=3.8,mew=.8,zorder=2)
            a.plot(p,i-.145, "o", ms=3.2, color=INK, mew=.4, zorder=4)
            a.plot(q,i+.145, "^", ms=3.8, color=RED, mfc="white", mew=.87, zorder=5)
            if min(h,w)<1<max(h,w):
                a.plot(3.75,i,"s",ms=3.25,c=RED,mew=0,clip_on=False)
        note(fig, x0+65, 25, "Priority / uniform", 8.5, ha="center")
    handles = [Line2D([],[],color=BLUE,marker="|",ms=5,lw=1.2),
               Line2D([],[],color="#748696",ls="--",lw=.85),
               Line2D([],[],color=INK,marker="o",ms=3.4,ls="none"),
               Line2D([],[],color=RED,marker="^",ms=4.5,mfc="white",ls="none"),
               Line2D([],[],color=RED,marker="s",ms=3,ls="none")]
    fig.legend(handles,["Reversal","One side",r"$H_2$",r"$W_2$","Opposite fixed rankings"],
               loc="center",bbox_to_anchor=(.5,.041),ncol=5,handlelength=1.5,columnspacing=1.4)
    save(fig,"fig09_intervals")


def radix():
    cells = defaultdict(list)
    for r in records(ROOT/"synthesis_and_treewidth/synthesis/results/sharing_pairs.csv"):
        val = Q(int(r["B_radix"]),int(r["B_group"]))
        assert val==Q(r["radix_over_group"])
        cells[int(r["m"]),int(r["ell"])].append(val)
    assert len(cells)==60 and all(len(v)==10 for v in cells.values())
    ms = sorted({m for m,l in cells})
    bits = sorted({l for m,l in cells})
    data = np.array([[math.log2(median(cells[m,l])) if (m,l) in cells else np.nan
                      for l in bits] for m in ms])
    fig = canvas(179)
    a = axis(fig,39,10,341,135,None)
    a.spines[:].set_visible(False)
    a.tick_params(length=0)
    cmap = LinearSegmentedColormap.from_list("ratio",[BLUE, "#FAFBFD", RED],N=257)
    heat = a.pcolormesh(data,vmin=-.6,vmax=.6,cmap=cmap,lw=.65,edgecolors="white")
    a.set(xticks=np.arange(len(bits))+.5,xticklabels=bits,xlabel=r"Bit length  $\ell$",
          yticks=np.arange(len(ms))+.5,yticklabels=ms,ylabel=r"Pieces  $m$",ylim=(len(ms),0))
    for i,m in enumerate(ms):
        for j,l in enumerate(bits):
            if np.isnan(data[i,j]):
                a.add_patch(plt.Rectangle((j,i),1,1,ec="white",fc=MIST,lw=.65))
                a.plot([j+.26,j+.74],[i+.9,i+.1],lw=.7,c=SLATE)
                continue
            g = cells[m,l]
            if min(g)<1<max(g):
                a.plot(j+.5,i+.5,"o",ms=5.6,mfc="white",mec=INK)
            if 1 in g:
                a.plot(j+.5,i+.5,"s",ms=4.7,mfc="white",mec=INK)
            # Exact boundary between the two signs in the observed matrix.
            if j and data[i,j]*data[i,j-1]<0:
                a.plot([j,j],[i,i+1],lw=1.35,c=INK)
            if i and data[i,j]*data[i-1,j]<0:
                a.plot([j,j+1],[i,i],lw=1.35,c=INK)
    cax = axis(fig,396,28,10,98,None)
    cb = fig.colorbar(heat, cax=cax, ticks=[-.6,-.3,0,.3,.6])
    cb.solids.set_rasterized(False)
    cb.solids.set_edgecolor("face")
    cb.outline.set_visible(False)
    cb.ax.tick_params(length=1.8)
    cb.set_label(r"$\log_2 M$")
    note(fig,396,14,"Grouping",8.4,RED,True)
    note(fig,396,141,"Radix",8.4,BLUE,True)
    save(fig,"sf03_radix")


def switches():
    def prod(b,r):
        if b<0:
            return 0
        q,t = divmod(b,r)
        return (q+1)**(r-t)*(q+2)**t
    fig = canvas(164)
    bs = np.arange(17)
    for j,r in enumerate([2,3,4]):
        title(fig, 3+156*j, 8, "abc"[j], ["Two deletions","Three deletions","Four deletions"][j])
        a = axis(fig, 35+146*j, 41, 134, 93)
        den = np.array([prod(int(b),r) for b in bs])
        binom = np.array([math.comb(int(b),r) for b in bs])
        single = np.array([prod(int(b)-1,r) for b in bs])
        best = np.maximum(single,binom)/den
        first = int(bs[best>1][0])
        assert first == r+5 and (r != 4 or (single[7] == 36 and binom[7] == 35))
        hline(a)
        a.axvline(first, color=SLATE, lw=.76, ls=":")
        a.plot(bs, single/den, color=BLUE, lw=1, ls=STYLES[0][2])
        a.plot(bs, binom/den, color=RED, lw=1, ls=STYLES[1][2])
        for ix,vals,style in [(binom<=single,single,0),(binom>=single,binom,1)]:
            a.plot(bs[ix],(vals/den)[ix],lw=0,ms=4.2,**key(style))
        equal = binom==single
        a.plot(bs[equal],best[equal],"o",ms=1.75,mew=0,c=BLUE)
        a.plot(first,best[first],marker="o",c="none",mec=INK,mew=.83,ms=8)
        a.annotate(f"{binom[first]} / {den[first]}", (first,best[first]),(first-3.1,2.31),
                   arrowprops=dict(arrowstyle="-",color=INK,lw=.78,shrinkB=5),ha="center",fontsize=8.6)
        a.text(.96,.08,[r"$R\ \to\ 2$",r"$R\ \to\ 9/2$",r"$R\ \to\ 32/3$"][j],ha="right",
               transform=a.transAxes,color=INK,fontsize=10)
        a.set(xticks=range(0,17,4), yticks=[0,1,2,3], ylim=(-.15,3.21),xlim=(-.55,16.55),
              xlabel=r"Cycle rank  $b$")
        if not j:
            a.set_ylabel(r"Ratio to $P_r(b)$")
        else:
            a.tick_params(axis="y",left=False,labelleft=False)
    fig.legend([Line2D([],[],**key(0)), Line2D([],[],**key(1))],
               [r"$P_r(b-1) / P_r(b)$",r"$\binom{b}{r} / P_r(b)$"],
               loc="center",bbox_to_anchor=(.50,.837),ncol=2,fontsize=9.4,columnspacing=3)
    save(fig,"sf04_switches")


def coverage():
    groups = defaultdict(list)
    for r in records(ROAD/"instances.csv"):
        if r["placement"]=="bernoulli" and r["V"]=="256":
            assert int(r["unit"]) == (int(r["A"])==1)
            groups[r["family"],float(r["eta"]),float(r["theta"])].append(r)
    assert len(groups)==24 and all(len(g)==20 for g in groups.values())
    fig = canvas(322)
    etas = sorted({p for f,p,t in groups})
    thetas = sorted({t for f,p,t in groups})
    for j,fam in enumerate(["G1","G2"]):
        left = 40+j*219
        title(fig, 3+j*232, 8, "ab"[j], ["G1   Arterial grids","G2   Serial corridors"][j])
        for k,param in enumerate(["x1","d111","unit"]):
            a = axis(fig,left,39+90*k,187,74)
            if k < 2:
                for i,eta in enumerate(etas):
                    data = [[int(r[param]) for r in groups[fam,eta,t]] for t in thetas]
                    trend(a,thetas,data,i,rf"$\eta={eta:.2f}$",fun=np.log2)
                a.set(ylim=(-1,36), yticks=[0,10,20,30])
                if (j,k)==(0,0):
                    a.legend(loc="lower center",ncol=3,bbox_to_anchor=(.5,1.08))
            else:
                for i,(measure,label) in enumerate([("A","$A=1$"),("x1","$H_1=1$")]):
                    count = [sum(int(r[measure])==1 for r in groups[fam,.15,t]) for t in thetas]
                    x = np.array(thetas)+(.032 if i else -.032)
                    a.bar(x,count,width=.055,label=label,color=TEAL if i else ICE,
                          edgecolor=TEAL if i else BLUE,hatch="//" if not i else None,lw=.65)
                    for t,n in zip(x,count):
                        a.text(t,n+.6,str(n),size=7.9,color=TEAL if i else BLUE,ha="center")
                a.set(ylim=(0,21),yticks=[0,5,10,15,20], xlabel=r"Marking probability  $\theta$")
                if not j:
                    a.legend(loc="upper left",ncol=2,bbox_to_anchor=(.05,.94))
                a.text(.05,.68 if not j else .93,r"$\eta=0.15$",va="top",transform=a.transAxes)
            a.set(xlim=(.115,.885),xticks=thetas)
            if k<2:
                a.tick_params(labelbottom=False)
            if not j:
                a.set_ylabel([r"$\log_2 H_1$",r"$\log_2 W_2$","Successes out of 20"][k],fontsize=9.4)
            else:
                a.tick_params(labelleft=False)
    save(fig,"sf05_coverage")


def timings():
    cells = defaultdict(dict)
    for r in records(ROAD/"runs.csv"):
        if (r["placement"],r["eta"],r["theta"])!=("bernoulli","0.15","0.4"):
            continue
        if r["method"] in ("Exact1","Exact2","SP","F1_10","F2_10"):
            assert r["status"]=="ok"
            cells[r["family"],int(r["V"]),r["method"]][r["id"],r["graph_sha256"]] = r
    assert len(cells)==54 and all(len(g)==20 for g in cells.values())
    fig = canvas(350)
    for i in range(2):
        for j,family in enumerate(("G1","G2")):
            left = 39+j*218
            a = axis(fig,left,40+i*97,191,73)
            title(fig,4+j*232,27+i*97,"abcd"[2*i+j],f"{family}   "+["One deletion","Two deletions"][i])
            vs = sorted({n for f,n,k in cells if f==family})
            for k, method in enumerate([f"Exact{i+1}",f"F{i+1}_10","SP"]):
                if k==2 and (i,j)!=(0,1):
                    continue
                data = [[float(r["kernel_ms"]) for r in cells[family,n,method].values()] for n in vs]
                trend(a,np.array(vs)*[.972,1.028,1][k],data,k,ms=3.6)
            log_ticks(a,"x",vs)
            a.set(yscale="log", xlim=(49,2720), ylim=[(.034,70),(.1,480)][i])
            a.yaxis.set_minor_locator(NullLocator())
            if i:
                a.set_xlabel(r"Vertices  $V$")
            else:
                a.tick_params(labelbottom=False)
            if not j:
                a.set_ylabel("Kernel time (ms)")
            else:
                a.tick_params(labelleft=False)
    fig.legend([Line2D([],[],**key(k)) for k in range(3)],
               ["Exact",r"FPTAS  $\epsilon=0.10$","SP"],loc="center",
               bbox_to_anchor=(.5,.975),ncol=3,columnspacing=2)
    common = cells["G2",2048,"Exact1"]
    sp = cells["G2",2048,"SP"]
    assert set(common)==set(sp)
    for j,(metric,scale) in enumerate([("kernel_ms",(.65,3.8)), ("wall_ms",(7.5,18.3))]):
        title(fig, 4+j*232, 248, "ef"[j],["G2   Kernel time","G2   Wall time"][j])
        a = axis(fig, 39+j*218, 262, 191, 69)
        d = np.array([(float(common[z][metric]),float(sp[z][metric])) for z in sorted(common)])
        wins = int((d[:,1]<d[:,0]).sum())
        for x,y in d:
            a.plot([0,1],[x,y],c="#92A9BE",lw=.6,alpha=.9)
        for i in (0,1):
            a.plot([i]*len(d),d[:,i],marker=["o","D"][i],ms=2.8,mew=.68,
                   mfc="white",mec=[BLUE,TEAL][i],ls="none")
        a.plot([0,1],np.median(d,axis=0),color=INK,ms=4.3,lw=1.35,marker="o")
        a.set(xticks=[0,1],xticklabels=["Exact","SP"],xlim=(-.13,1.13),ylim=scale,ylabel="Time (ms)")
        note(fig,226+j*218,248,f"SP faster   {wins} / {len(d)}",8.35,TEAL,True,"right")
    save(fig,"sf06_timings")


if __name__ == "__main__":
    compilation()
    budget()
    rates()
    layouts()
    intervals()
    radix()
    switches()
    coverage()
    timings()

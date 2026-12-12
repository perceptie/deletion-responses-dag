#!/usr/bin/env python3
"""Rebuild quantitative figures from the original suites and placement analysis."""
import csv
import math
import os
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle
from matplotlib.ticker import ScalarFormatter, NullLocator
import numpy as np

BASE = Path(__file__).resolve().parents[2]
LOCAL = BASE.parent / "code" / "deletion-responses-dag"
ROOT = Path(os.getenv("ARTIFACT_DIR", BASE if (BASE / "corridor_case_study").exists() else LOCAL))
ANALYSIS = Path(os.getenv("ANALYSIS_DIR", (BASE if (BASE / "analysis").is_dir() else LOCAL) / "analysis"))
OUT = Path(os.getenv("FIG_OUT_DIR", Path(__file__).resolve().parents[1] / "assets"))
TW = ROOT / "synthesis_and_treewidth/treewidth/results"
ENV = ROOT / "auditing_and_multideletion/envdp/results"
OUT.mkdir(parents=True, exist_ok=True)
INK, BLUE, RED, TEAL = "#152D40", "#195581", "#A13D1F", "#00695F"
GRAY, LIGHT, GRID, PURPLE = "#526675", "#B4C5CF", "#DCE6EB", "#694484"
STYLE = [(BLUE,"o","-"), (RED,"^","--"), (TEAL,"s","-."), (PURPLE,"D",":")]
plt.rcParams.update({
    "font.family":"serif", "font.serif":["Times New Roman","TeX Gyre Termes","Times","STIXGeneral"],
    "font.size":9, "mathtext.fontset":"stix", "axes.linewidth":.62, "axes.edgecolor":GRAY,
    "axes.labelcolor":INK, "text.color":INK, "axes.spines.top":False, "axes.spines.right":False,
    "xtick.color":INK,"ytick.color":INK, "xtick.labelsize":8.3, "ytick.labelsize":8.3,
    "axes.axisbelow":True, "legend.frameon":False, "legend.fontsize":8.4,
    "xtick.major.size":2.4, "ytick.major.size":2.4,"xtick.major.pad":2.5,"ytick.major.pad":2.5,
    "axes.labelpad":2.8, "pdf.fonttype":42, "svg.fonttype":"none", "svg.hashsalt":"responses",
    "lines.linewidth":1.1, "lines.markersize":4, "savefig.facecolor":"white"
})


def records(file):
    with file.open() as stream:
        yield from csv.DictReader(stream)


def canvas(h):
    return plt.figure(figsize=(468/72.27,h/72.27))


def title(fig, left, top, name):
    fig.text(left,top,name,fontsize=10.1,weight="bold",va="top")


def save(fig, stem):
    for ext in ("pdf","svg"):
        meta = {"CreationDate":None} if ext == "pdf" else {"Date":None}
        dest = OUT / f"{stem}.{ext}"
        fig.savefig(dest, metadata=meta)
        if ext == "svg":
            lines = dest.read_text(encoding="utf8").splitlines()
            dest.write_text("".join(line.rstrip() + "\n" for line in lines), encoding="utf8")
    plt.close(fig)


def grid(ax, axis="y"):
    ax.grid(axis=axis,color=GRID,lw=.52)
    ax.yaxis.set_minor_locator(NullLocator())


def trend(ax, x, grouped, style, label, **kw):
    col,mark,ls = STYLE[style]
    lo,mid,hi = np.array([np.percentile(v,[25,50,75]) for v in grouped]).T
    ax.errorbar(x,mid,[mid-lo,hi-mid],marker=mark,color=col,ls=ls,
                lw=1.15,capsize=1.6,elinewidth=.78,markeredgewidth=.85,
                mfc="white" if style%2 else col,label=label,**kw)


def treewidth():
    random = defaultdict(list)
    for r in records(TW/"v3c_tw_random_raw.csv"):
        random[int(r["m"]),int(r["s"])].append((int(r["tw_ub"]),int(r["B"])))
    general = {r["target_sha256"]:int(r["B"]) for r in records(TW/"v3c_tw_explicit.csv") if r["s"]=="1"}
    relative = {(r["family"],int(r["m"])):int(r["B"])/general[r["target_sha256"]]
                for r in records(TW/"v3c_tw_collapse.csv")}
    assert sum(map(len,random.values()))==260 and len(relative)==16
    fig=canvas(169)
    title(fig,.005,.99,"(a)  Sharing counters across pieces")
    title(fig,.532,.99,"(b)  The same target, two constructions")
    a,b=fig.subplots(1,2)
    fig.subplots_adjust(left=.092,right=.984,bottom=.20,top=.805,wspace=.36)
    ms=[16,32,64,128]
    for i,m in enumerate(ms):
        series=[random[key] for key in sorted(random) if key[0]==m]
        trend(a,[median(v for v,_ in group) for group in series],
              [[B for _,B in group] for group in series],i,rf"$m={m}$")
    a.set(xscale="log",yscale="log",xlabel="Certified treewidth upper bound",ylabel="Budget  V + E")
    a.set_xticks([4,8,16,32,64,128],["4","8","16","32","64","128"])
    a.set_ylim(450,165000)
    a.xaxis.set_minor_locator(NullLocator())
    for i,(name,txt) in enumerate([("zero","Zero"),("square","Square"),("rotation","Rotation"),("sha256","SHA-256")]):
        col,mk,ls=STYLE[i]
        b.plot(range(4),[relative[name,m] for m in ms],marker=mk,ls=ls,color=col,label=txt,
               mfc="white" if i%2 else col)
    b.axhline(1,color=GRAY,ls=(0,(3,2)),lw=.75)
    b.set_xticks(range(4),ms)
    b.set(xlabel="Number of pieces  m",ylabel="Specialized / block budget",ylim=(.18,max(relative.values())+.13))
    for ax in (a,b):
        grid(ax)
        ax.legend(loc="lower center",bbox_to_anchor=(.5,1.018),ncol=4,columnspacing=.7,
                  handlelength=1.1,handletextpad=.35,borderaxespad=0,borderpad=0,fontsize=8)
    save(fig,"fig03_sharing")


def capacity():
    # Closed forms and rounded, outward-facing bounds of Theorems 17--19.
    g=math.log2(5)/11
    fig=canvas(142)
    title(fig,.006,.99,"(a)  Path growth")
    title(fig,.32,.99,"(b)  Prefix capacity")
    title(fig,.689,.99,"(c)  Separation")
    a=fig.add_axes([.105,.22,.177,.565])
    b=fig.add_axes([.403,.22,.232,.565])
    c=fig.add_axes([.774,.22,.204,.565])
    for ax,names,limits in [(a,["TTSP","Planar","tw ≤ 3","DAG"],(.204,.24)),
                            (b,["TTSP","Planar","tw ≤ 8","tw ≤ 10","DAG"],(.315,.477)),
                            (c,["TTSP",r"$2\gamma_{\mathcal{S}}$","tw ≤ 8"],(.42142,.42336))]:
        ax.set_yticks(range(len(names)),names)
        ax.set_ylim(len(names)-.5,-.5)
        ax.set_xlim(limits)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y",length=0)
        grid(ax,"x")
    for i,v in enumerate([g]+[math.log2(5)/10]*3):
        a.plot(v,i,marker="D",color=BLUE,ms=5)
    a.set_xticks([.21,.22,.23,.24])
    b.set_xticks([.32,.36,.40,.44])
    c.set_xticks([.4215,.4225,.4233])
    def bound(ax,x,y,sign):
        width=np.ptp(ax.get_xlim())
        col=TEAL if sign>0 else RED
        ax.plot(x,y,"|",color=col,ms=7,mew=1.25)
        ax.annotate("",(x+sign*width*.116,y),(x,y),
                    arrowprops=dict(arrowstyle="-|>",color=col,lw=1.0,shrinkA=0,shrinkB=0))
    b.hlines(0,.3289303997,.42170436,color=LIGHT,lw=1.4)
    for x,y in [(.3289303997,0),(.3825422658,1),(.4230640031,2),(.4266129608,3)]:
        bound(b,x,y,1)
    bound(b,.42170436,0,-1)
    b.plot(math.log2(5)/5,4,"D",color=BLUE,ms=5)
    c.axvline(2*g,color=GRAY,lw=.75,ls="--",ymin=.22,ymax=.78)
    c.plot(2*g,1,"D",ms=4,color=GRAY)
    bound(c,.42170436,0,-1)
    bound(c,.4230640031,2,1)
    c.text(.4218,0,"< 0.42170436",color=RED,va="center",fontsize=8.5,bbox=dict(fc="white",ec="none",pad=.3))
    c.text(.42293,2,"> 0.423064",ha="right",va="center",color=TEAL,fontsize=8.5,bbox=dict(fc="white",ec="none",pad=.3))
    fig.text(.5,.022,"Logarithmic growth per unit of budget (base 2)",ha="center",color=GRAY)
    save(fig,"fig05_capacity")


def benchmarks():
    counts=defaultdict(dict)
    for r in records(ENV/"v3a_sp_raw.csv"):
        if r["family"]=="TTSP":
            counts[int(r["V"]),r["replicate"],r["graph_sha256"]][r["method"]]=float(r["kernel_ms"])
    speeds=defaultdict(list)
    for (n,_,_),r in counts.items():
        speeds[n].append(r["EnvDP-Exact"]/r["SP-EnvDP"])
    peak=defaultdict(list)
    for r in records(ENV/"v3b_r2_raw.csv"):
        if r["family"]=="SUBSET-SUM" and r["status"]=="ok":
            peak[int(r["parameter"]),r["method"]].append(int(r["peak_states"]))
    fig=canvas(153)
    a,b,c=fig.subplots(1,3)
    fig.subplots_adjust(left=.065,right=.985,wspace=.39,top=.782,bottom=.227)
    for x,name in zip([.003,.341,.679],["(a)  TTSP speedup","(b)  Completed runs","(c)  Peak states"]):
        title(fig,x,.99,name)
    vs=sorted(speeds)
    assert all(len(speeds[v])==30 for v in vs)
    trend(a,range(len(vs)),[speeds[v] for v in vs],2,"Exact / SP")
    a.set_xticks([0,2,4,7],[vs[i] for i in [0,2,4,7]])
    a.set_ylim(bottom=0)
    a.set_xlabel("Vertices")
    a.axhline(1,ls="--",color=GRAY,lw=.7)
    ns=sorted({n for n,_ in peak})
    x=np.arange(len(ns))
    exact=np.array([len(peak[n,"Exact"]) for n in ns])
    assert sum(10-exact)==38
    b.bar(x,exact,.7,color=BLUE)
    b.bar(x,10-exact,.7,bottom=exact,color=GRID,hatch="//",edgecolor=GRAY,lw=.45)
    b.set_ylim(0,10)
    b.set_yticks([0,5,10])
    c.set_yscale("log")
    for i,method in enumerate(["Exact","FPTAS(0.1)","FPTAS(0.05)"]):
        valid=[j for j,n in enumerate(ns) if peak[n,method]]
        trend(c,np.array(valid)+(i-1)*.12,[peak[ns[j],method] for j in valid],i,method,ms=3.4)
    c.set_ylim(1,50000)
    c.set_yticks([1,100,10000])
    for ax in (b,c):
        ax.set_xticks(x,ns)
        ax.set_xlabel("Subset sum stages  n")
    for ax in (a,b,c):
        grid(ax)
    c.text(3.6,60,"Exact",color=BLUE,fontsize=8.4)
    c.text(2.6,8,"Both tolerances",color=TEAL,fontsize=8.3)
    for xx,txt in [(.173,"Time ratio  Exact / SP"),(.5,"Exact and timeouts (hatched)"),(.837,"Completed runs only")]:
        fig.text(xx,.835,txt,ha="center",fontsize=8.6,color=GRAY)
    save(fig,"fig06_audits")


def placement():
    data=defaultdict(list)
    counts=defaultdict(int)
    for r in records(ANALYSIS/"pairs.csv"):
        if r["eta"]=="0.15":
            data[r["family"],int(r["V"])].append(math.log2(int(r["one_priority"])/int(r["one_uniform"])))
    for r in records(ANALYSIS/"corridors.csv"):
        if r["eta"]=="0.15":
            counts[int(r["V"])]+=int(r["feasible"])
    fig=canvas(166)
    a,b=fig.subplots(1,2)
    fig.subplots_adjust(left=.077,right=.882,bottom=.178,top=.824,wspace=.365)
    for col,(fam,ax) in enumerate(zip(["G1","G2"],[a,b])):
        title(fig,.004+col*.477,.99,["(a)  G1   Arterial grids","(b)  G2   Interchanges in series"][col])
        vs=sorted(n for f,n in data if f==fam)
        ax.set_yticks(range(len(vs)),[f"{n:,}" for n in vs])
        ax.tick_params(axis="y",length=0)
        ax.spines["left"].set_visible(False)
        ax.set_ylim(5.55,-.55)
        ax.set_xlim([(-5,23),(-5,90)][col])
        ax.axvline(0,color=GRAY,lw=.85,ls=(0,(3,2)))
        for j,v in enumerate(vs):
            ds=data[fam,v]
            assert len(ds)==20
            lo,m,hi=np.percentile(ds,[25,50,75])
            ax.axhline(j,lw=.5,color=GRID)
            ax.scatter(ds,j+np.linspace(-.24,.24,20),s=6.5,facecolors="none",edgecolors=GRAY,lw=.55)
            color=BLUE if m<0 else RED
            ax.plot([lo,hi],[j,j],color=color,lw=2.4,solid_capstyle="butt")
            ax.plot(m,j,marker="D",ms=4.5,mfc=color,mec="white",mew=.5)
            if col:
                ax.text(1.19,j,f"{counts[v]} / 20",transform=ax.get_yaxis_transform(),
                        ha="center",va="center",color=TEAL,weight="bold")
    fig.text(.946,.861,"Correctable",ha="center",color=TEAL,weight="bold",size=8.5)
    fig.text(.48,.016,r"Single-deletion ambiguity     $\log_2$(path priority / uniform)",ha="center")
    for xx in (.034,.511):
        fig.text(xx,.857,"Vertices",ha="center",size=8.2,color=GRAY)
    save(fig,"fig08_placement")


def phase():
    values=defaultdict(list)
    source=ROOT/"synthesis_and_treewidth/synthesis/results/sharing_pairs.csv"
    for r in records(source):
        values[int(r["m"]),int(r["ell"])].append(Fraction(r["radix_over_group"]))
    assert len(values)==60 and all(len(v)==10 for v in values.values())
    ms=sorted({m for m,l in values})
    bits=sorted({l for m,l in values})
    a=np.array([[float(median(values[m,l])) if (m,l) in values else np.nan for l in bits] for m in ms])
    fig=canvas(188)
    ax=fig.add_axes([.082,.17,.775,.775])
    cmap=LinearSegmentedColormap.from_list("ratio",[BLUE,"#F9F9F5",RED])
    scale=np.nanmax(np.abs(np.log2(a)))
    heat=ax.imshow(np.log2(a),norm=TwoSlopeNorm(0,-scale,scale),cmap=cmap,aspect="auto")
    for i,m in enumerate(ms):
        for j,l in enumerate(bits):
            v=a[i,j]
            if np.isnan(v):
                ax.add_patch(Rectangle((j-.5,i-.5),1,1,hatch="///",edgecolor=LIGHT,fc="white",lw=.3))
                continue
            raw=values[m,l]
            sym="*" if min(raw)<1<max(raw) else ("†" if 1 in raw else "")
            dark=abs(math.log2(v))/scale>.65
            ax.text(j,i,f"{v:.3f}"+sym,ha="center",va="center",color="white" if dark else INK,fontsize=8.9)
    ax.set_xticks(range(len(bits)),bits)
    ax.set_yticks(range(len(ms)),ms)
    ax.set(xlabel=r"Coefficient length  $\ell$ (bits)",ylabel="Active pieces  m")
    ax.set_xticks(np.arange(len(bits)-1)+.5,minor=True)
    ax.set_yticks(np.arange(len(ms)-1)+.5,minor=True)
    ax.tick_params(which="minor",length=0)
    ax.grid(which="minor",lw=.6,color="white")
    cb=fig.colorbar(heat,cax=fig.add_axes([.888,.17,.018,.775]))
    cb.set_label(r"$\log_2$ budget ratio")
    save(fig,"sf02_ratio")


def layers():
    def product(b,r):
        q,t=divmod(b,r)
        return (q+1)**(r-t)*(q+2)**t
    fig=canvas(147)
    axes=fig.subplots(1,2,sharey=True)
    fig.subplots_adjust(left=.09,right=.977,wspace=.108,bottom=.21,top=.83)
    for j,(r,ax) in enumerate(zip([2,3],axes)):
        title(fig,.005+.505*j,.98,["(a)  Two deletions","(b)  Three deletions"][j])
        bs=range(0,17)
        ratios=[max(math.comb(b,r),product(b-1,r) if b else 0)/product(b,r) for b in bs]
        first=next(b for b,y in enumerate(ratios) if y>1)
        col,mk,ls=STYLE[j]
        ax.axhline(1,color=GRAY,ls="--",lw=.8)
        ax.axvline(first,color=GRAY,ls=":",lw=.7)
        ax.plot(bs,ratios,color=col,marker=mk,ms=3.3)
        ax.annotate(["21 / 20","56 / 48"][j],(first,ratios[first]),(first-4,1.7),
                    arrowprops=dict(arrowstyle="->",color=col,lw=.8),ha="center",color=col)
        ax.text(.95,.08,["Limit  2","Limit  9/2"][j],ha="right",transform=ax.transAxes,color=GRAY)
        ax.set_xticks(sorted(set([0,4,first,8,12,16])))
        ax.set(xlabel=r"Cycle rank  $b$",ylim=(-.1,2.9))
        grid(ax)
    axes[0].set_ylabel(r"Capacity ratio  $H_F^{(r)} / H_0^{(r)}$")
    save(fig,"sf03_layers")


def timings():
    rows=defaultdict(list)
    for r in records(ROOT/"corridor_case_study/runs.csv"):
        if r["placement"]=="bernoulli" and r["eta"]=="0.15" and r["theta"]=="0.4" and r["status"]=="ok":
            rows[r["family"],r["method"],int(r["V"])].append(float(r["kernel_ms"]))
    fig=canvas(257)
    ax=fig.subplots(2,2,sharey="row",sharex="col")
    fig.subplots_adjust(left=.099,right=.979,wspace=.102,hspace=.35,top=.806,bottom=.128)
    for i in range(2):
        for j,family in enumerate(["G1","G2"]):
            a=ax[i,j]
            title(fig,.091+.463*j,.892-.392*i,f"({chr(97+2*i+j)})  {family},   r = {i+1}")
            vs=sorted({v for f,k,v in rows if f==family})
            a.set(xscale="log",yscale="log")
            for k,(solver,txt) in enumerate([(f"Exact{i+1}","Exact"),(f"F{i+1}_10",r"FPTAS  $\varepsilon=0.10$"),("SP","SP-EnvDP")]):
                if k==2 and (i,j)!=(0,1):
                    continue
                obs=[rows[family,solver,n] for n in vs]
                assert len(vs)==6 and all(len(g)==20 for g in obs)
                trend(a,vs,obs,k,txt)
            a.set_xticks(vs,vs)
            a.xaxis.set_minor_locator(NullLocator())
            grid(a)
            if not j:
                a.set_ylabel("Kernel time (ms)")
            if i:
                a.set_xlabel("Vertices")
    fig.legend(*ax[0,1].get_legend_handles_labels(),loc="upper center",ncol=3,fontsize=9.1)
    save(fig,"sf04_time")


if __name__=="__main__":
    treewidth()
    capacity()
    benchmarks()
    placement()
    phase()
    layers()
    timings()

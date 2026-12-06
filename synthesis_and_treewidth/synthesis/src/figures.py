"""Render the two requested data figures from the completed, offline CSVs."""
import csv
import os
import tempfile
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results"


def main():
    with tempfile.TemporaryDirectory(dir=OUT) as mplcache:
        os.environ["MPLCONFIGDIR"]=mplcache
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.colors as colors
        import numpy as np
        plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
        rows=list(csv.DictReader((OUT/"sharing_phase.csv").open()))
        ms=sorted({int(r["m"]) for r in rows})
        ells=sorted({int(r["ell"]) for r in rows})
        matrix=np.full((len(ms),len(ells)),np.nan)
        labels={}
        for r in rows:
            i,j=ms.index(int(r["m"])),ells.index(int(r["ell"]))
            if r["median"]:
                ratio=float(Fraction(r["median"]))
                matrix[i,j]=np.log2(ratio)
                mixed=int(r["radix_wins"])*int(r["group_wins"])>0
                labels[i,j]=f"{ratio:.2f}"+("*" if mixed else "")
            else:
                labels[i,j]="—"
        colorset=colors.LinearSegmentedColormap.from_list("architecture",["#327889","#f8f6f0","#ba704d"])
        colorset.set_bad("#e5e7e7")
        limit=max(abs(np.nanmin(matrix)),abs(np.nanmax(matrix)))
        fig,ax=plt.subplots(figsize=(10.4,5.5),layout="constrained")
        ax.imshow(matrix,cmap=colorset,vmin=-limit,vmax=limit,aspect="auto")
        for (i,j),label in labels.items():
            ax.text(j,i,label,ha="center",va="center",color="#10252a",fontsize=10)
        ax.set(xticks=range(len(ells)),xticklabels=ells,yticks=range(len(ms)),yticklabels=ms,
               xlabel="Leading-slope bit length ℓ",ylabel="Active width m")
        ax.set_title("Shared suffixes by total budget (V + E)",loc="left",fontweight="bold",pad=13)
        fig.supxlabel("Median radix / row-group budget    •    <1 radix wins    •    >1 row-group wins\n* Both architectures win on individual draws in this cell.    — Infeasible integer envelope.",fontsize=10)
        fig.savefig(OUT/"sharing_phase.png",dpi=180)
        plt.close(fig)
        rays=list(csv.DictReader((OUT/"frontier_rays.csv").open()))
        fig=plt.figure(figsize=(10.8,6.2),layout="constrained")
        grid=fig.add_gridspec(2,2,height_ratios=[1.4,1])
        color="#256777"
        for col,(target,formula,title) in enumerate((("affine",63,"Affine response  x + 64"),
                                                     ("constant",62,"Constant–linear response  max(64, x)"))):
            data=[r for r in rays if r["target"]==target and r["H"]=="64"]
            ax=fig.add_subplot(grid[0,col])
            marks=fig.add_subplot(grid[1,col],sharex=ax)
            first=min(int(r["V_min"]) for r in data)
            xs=np.arange(first,74)
            ax.plot(xs,xs+formula,color=color,lw=2.4)
            ax.scatter([first],[first+formula],color=color,s=27)
            ax.set_xlim(5,74)
            ax.set_ylim(65,140)
            ax.set_ylabel("Minimum edges at fixed V")
            ax.set_title(title,loc="left",fontweight="bold",fontsize=12)
            ax.tick_params(labelbottom=False)
            ax.grid(axis="y",alpha=.18)
            ax.text(.08,.78,f"E = V + {formula}",transform=ax.transAxes,color=color)
            selected=[r for r in data if r["r"]!="0"]
            names={"DAG":"Unrestricted","DAG-depth1":"Depth ≤1","DAG-no-direct":"No direct edge","TTSP":"TTSP"}
            for i,r in enumerate(selected):
                x=int(r["V_min"])
                marks.plot([x,73],[i,i],color="#87aeb0",lw=1.6)
                marks.scatter([x],[i],s=20,color=color)
                marks.annotate(str(x),(x,i),xytext=(-5,0),textcoords="offset points",ha="right",va="center",fontsize=8)
            marks.set(yticks=range(len(selected)),yticklabels=[names.get(r["graph_class"],"Word length "+r["r"]) for r in selected],xlabel="Vertices V")
            marks.set_ylim(len(selected)-.45,-.55)
            marks.tick_params(axis="y",length=0,labelsize=9)
            marks.spines["left"].set_visible(False)
        fig.suptitle("Fixed-vertex frontiers and feasible ranges",fontsize=14,fontweight="bold")
        fig.savefig(OUT/"frontiers.png",dpi=180)
        plt.close(fig)
        print("Matplotlib",matplotlib.__version__,"wrote sharing_phase.png and frontiers.png")


if __name__=="__main__":
    main()

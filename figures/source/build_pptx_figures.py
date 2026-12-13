#!/usr/bin/env python3
"""Six one-slide PowerPoint figures with grouped, editable vector objects.
Coordinates and type sizes are specified in points at manuscript scale.
"""
from pathlib import Path
from datetime import datetime, timezone
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import math
import os
import re
import shutil
import subprocess
import tempfile

from lxml.etree import SubElement
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

OUT = Path(os.environ.get("FIG_OUT_DIR", Path(__file__).resolve().parents[1]/"assets")).resolve()
OUT.mkdir(parents=True, exist_ok=True)
INK, SLATE, LIGHT, MIST = "172B43", "475F76", "B4C3D0", "EFF3F7"
BLUE, RED, TEAL, PURPLE = "245DA6", "B34222", "00736A", "724397"
ICE, PEACH, FOAM, WHITE = "E3EFFC", "FCE7D9", "DBF2EC", "FFFFFF"
rgb = RGBColor.from_string
slides = []


def start(h):
    global prs, slide, group, vertices, connectors
    vertices, connectors = {}, []
    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(468), Pt(h)
    props = prs.core_properties
    props.author, props.comments, props.last_modified_by = "Zixi Wang and Weimin Wu", "", ""
    props.created = props.modified = datetime(2026, 12, 13, tzinfo=timezone.utc)
    pack = prs.part.package
    for rel in list(pack._rels.values()):
        if rel.reltype.endswith(("/thumbnail", "/extended-properties")):
            pack.drop_rel(rel.rId)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(WHITE)
    group = slide.shapes


def panel(name):
    global group
    g = slide.shapes.add_group_shape()
    g.name = name
    group = g.shapes


def save(stem):
    bind_vertices()
    path = OUT / (stem+".pptx")
    prs.core_properties.title = stem
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp)/path.name
        prs.save(file)
        with ZipFile(file) as src, ZipFile(path, "w") as dst:
            for name in sorted(src.namelist()):
                z = ZipInfo(name, (2026, 12, 13, 0, 0, 0))
                dst.writestr(z, src.read(name), compress_type=ZIP_DEFLATED)
    slides.append(path)


def plain(shape, name):
    shape.name = name
    shape.shadow.inherit = False
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)
    return shape


def text(x, y, value, size=9, col=INK, bold=False, mathfont=False, align="center", w=None):
    value = str(value)
    width = w or (size*(len(value)*.62+.85))
    lx = x - {"left":0,"center":width/2,"right":width}[align]
    end = min(467.8, lx+width)
    lx = max(.2,lx)
    width = end-lx
    ht = 1.35*size
    s = plain(group.add_textbox(Pt(lx),Pt(y-ht/2),Pt(width),Pt(ht)),value)
    t = s.text_frame
    t.auto_size = None
    t.margin_top = t.margin_left = t.margin_bottom = t.margin_right = 0
    t.vertical_anchor = MSO_ANCHOR.MIDDLE
    t.word_wrap = False
    p = t.paragraphs[0]
    p.alignment = getattr(PP_ALIGN,align.upper())
    p.space_before = p.space_after = Pt(0)
    for chunk in re.split("([₀₁₂₃₄²])",value):
        if not chunk:
            continue
        r = p.add_run()
        small = chunk in "₀₁₂₃₄²" and len(chunk)==1
        r.text = chunk.translate(str.maketrans("₀₁₂₃₄²","012342"))
        f = r.font
        f.name = "Times New Roman" if mathfont else "Arial"
        f.size, f.italic, f.bold = Pt(size), bool(mathfont), bold
        f.color.rgb = rgb(col)
        if small:
            r._r.get_or_add_rPr().set("baseline", "31000" if chunk=="²" else "-16800")
    return s


def line(p, q, col=SLATE, weight=.9, tip=False, dash=False, name="Rule"):
    s = plain(group.add_connector(MSO_CONNECTOR.STRAIGHT, *(Pt(x) for x in (*p,*q))),name)
    s.line.color.rgb, s.line.width = rgb(col), Pt(weight)
    ln = s._element.spPr.get_or_add_ln()
    if dash:
        SubElement(ln,qn("a:prstDash"),val="dash")
    if tip:
        SubElement(ln,qn("a:tailEnd"),type="triangle",w="med",len="med")
    return s


def shape(kind, x, y, w, h, fill, stroke=None, lw=.8, name="Mark"):
    s = plain(group.add_shape(kind, Pt(x),Pt(y),Pt(w),Pt(h)),name)
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if stroke:
        s.line.color.rgb, s.line.width = rgb(stroke), Pt(lw)
    else:
        s.line.fill.background()
    return s


def dot(p, r=3.1, fill=WHITE, col=INK, name="Vertex"):
    s = shape(MSO_SHAPE.OVAL, p[0]-r, p[1]-r, 2*r, 2*r, fill, col, .95, name)
    if name=="Vertex":
        vertices[p] = s
    return s


def cell(x, y, w, h, col, stroke=None, name="Cell"):
    return shape(MSO_SHAPE.RECTANGLE, x-w/2,y-h/2,w,h,col,stroke,.5,name)


def bind_vertices():
    """Keep arcs as freeforms (Office apps can flatten custom curved connectors).

    Attach straight edges to ports at their actual angles, even on high-degree vertices."""
    links = {}
    for arrow, p, q in connectors:
        for u,v,end in [(p,q,"st"),(q,p,"end")]:
            a = math.atan2(v[1]-u[1],v[0]-u[0])
            link = arrow._element.nvCxnSpPr.find(qn("p:cNvCxnSpPr"))
            loc = links.setdefault(u, [])
            SubElement(link,qn("a:"+end+"Cxn"),id=str(vertices[u].shape_id),idx=str(len(loc)))
            loc.append(a)
    for center, angles in links.items():
        sp = vertices[center]._element.spPr
        sp.remove(sp.find(qn("a:prstGeom")))
        geom = SubElement(sp,qn("a:custGeom"))
        sp.remove(geom)
        sp.insert(1,geom)
        SubElement(geom,qn("a:avLst"))
        rules = SubElement(geom,qn("a:gdLst"))
        SubElement(geom,qn("a:ahLst"))
        ports = SubElement(geom,qn("a:cxnLst"))
        for i,a in enumerate(angles):
            for axis,val in [("w",math.cos(a)),("h",math.sin(a))]:
                n = round(50000*(1+val))
                SubElement(rules,qn("a:gd"),name=axis+str(i),fmla=f"*/ {axis} {n} 100000")
            c = SubElement(ports,qn("a:cxn"),ang=str(round((math.degrees(a)%360)*60000)))
            SubElement(c,qn("a:pos"),x="w"+str(i),y="h"+str(i))
        SubElement(geom,qn("a:rect"),l="l",t="t",r="r",b="b")
        path = SubElement(SubElement(geom,qn("a:pathLst")),qn("a:path"),w="10000",h="10000")
        SubElement(SubElement(path,qn("a:moveTo")),qn("a:pt"),x="5000",y="0")
        for points in [[(7761,0),(10000,2239),(10000,5000)],[(10000,7761),(7761,10000),(5000,10000)],
                       [(2239,10000),(0,7761),(0,5000)],[(0,2239),(2239,0),(5000,0)]]:
            bez = SubElement(path,qn("a:cubicBezTo"))
            for u,v in points:
                SubElement(bez,qn("a:pt"),x=str(u),y=str(v))
        SubElement(path,qn("a:close"))


def edge(p, q, marked=False, r=3.1, t=.48, col=None, wt=None):
    """Observed edges carry a transverse tick in addition to the colour."""
    length = math.dist(p,q)
    dx,dy = [(b-a)/length for a,b in zip(p,q)]
    col = col or (RED if marked else SLATE)
    wt = wt or (1.48 if marked else 1.05)
    arrow = line((p[0]+dx*r,p[1]+dy*r),(q[0]-dx*(r+.35),q[1]-dy*(r+.35)),col,wt,True,
         name="Observed edge" if marked else "Silent edge")
    connectors.append((arrow,p,q))
    if marked:
        x,y = [a+(b-a)*t for a,b in zip(p,q)]
        line((x-dy*3.0,y+dx*3.0),(x+dy*3.0,y-dx*3.0),RED,1.65,name="Sensor")


def arc(p,q,rise,r=3.1,col=SLATE):
    """Single cubic edge between horizontally aligned nodes, editable in PowerPoint."""
    x,y = p
    width = q[0]-x-2*r*.48
    assert y==q[1] and width>0
    y0 = y + math.copysign(r*.92,rise)
    s = shape(MSO_SHAPE.RECTANGLE,x+r*.48,min(y0,y0+rise),width,abs(rise),
              None,col,1.05,"Silent edge (arc)" if col==SLATE else "Observed edge (arc)")
    sp = s._element.spPr
    sp.remove(sp.find(qn("a:prstGeom")))
    geom = SubElement(sp,qn("a:custGeom"))
    sp.remove(geom)
    sp.insert(1,geom)
    for tag in ["avLst","gdLst","ahLst","cxnLst"]:
        SubElement(geom,qn("a:"+tag))
    path = SubElement(SubElement(geom,qn("a:pathLst")),qn("a:path"),w="10000",h="10000",fill="none")
    def pt(node,u,v):
        SubElement(node,qn("a:pt"),x=str(u),y=str(10000-v if rise<0 else v))
    pt(SubElement(path,qn("a:moveTo")),0,0)
    bez = SubElement(path,qn("a:cubicBezTo"))
    for u,v in ((1950,10000),(8050,10000),(10000,0)):
        pt(bez,u,v)
    SubElement(sp.get_or_add_ln(),qn("a:tailEnd"),type="triangle",w="med",len="med")


def heading(x,letter,caption,w):
    text(x,8,letter,10,INK,True,align="left",w=11)
    text(x+14,8,caption,9.25,INK,True,align="left",w=w-14)


def source(x,y,width=110,h=18,r=3.1,alpha=True,arc_height=1.98):
    a,b,c,d,e = [(x+u*width,y+v*h) for u,v in [(0,0),(.34,0),(.68,-1),(.68,1),(1,0)]]
    arc(a,e,-arc_height*h,r)
    for p,q in ((a,b),(b,c),(c,e),(b,e),(b,d),(d,e)):
        edge(p,q,p==a,r)
    for p in (a,b,c,d,e):
        dot(p,r,INK if p in (a,e) else WHITE)
    if alpha:
        text(x+.153*width,y-9,"α",11,RED,True,True)
    return a,b,c,d,e


def switch():
    start(143)
    panel("Panel headings")
    heading(3,"a","Two layouts",168)
    heading(183,"b","Full traces",96)
    heading(291,"c","Responses",165)
    words = [(("αβ","α","α"),("β","ε","ε")),(("α","α","α"),("γ","γ","γ"))]
    for i,(tag,col) in enumerate((("P",BLUE),("Q",PURPLE))):
        panel("Layout "+tag+" with the common downstream fork")
        y=48+i*62
        text(8,y,tag,12.5,col,True,True)
        # Source, two junctions and sink. All branches have two edges.
        xs=(21,70,119,161)
        cell(141.5,y,38,51,MIST,name="Shared extension")
        text(149,y-19,"S",10,SLATE,True,True)
        for j,dy in enumerate(((-15,15),(-17,0,17),(-12,12))):
            u,v=(xs[j],y),(xs[j+1],y)
            for k,d in enumerate(dy):
                m=((u[0]+v[0])/2,y+d)
                label=({(0,0):"α",(1,0):"β",(2,0):"δ"} if i==0 else
                       {(0,0):"α",(0,1):"γ",(2,0):"δ"}).get((j,k))
                edge(u,m,label is not None,r=2.7,t=.49)
                edge(m,v,r=2.7)
                dot(m,2.65)
                if label:
                    text(u[0]+(9 if j==2 else 7),y+(-18 if d<0 else 18),label,10.8,RED,True,True)
        for x in xs:
            dot((x,y),3.05,INK)
        text(119,y+13,"t",10.3,INK,False,True)
        text(161,y+13,"t′",10.3,INK,False,True,w=12)
        panel("Full traces for "+tag)
        for j,trace_row in enumerate(words[i]):
            for k,w in enumerate(trace_row):
                x1,y1=198+k*30,y+(j-.5)*19
                bg = (ICE if w=="ε" else PEACH if w=="αβ" else MIST)
                cell(x1,y1,28.8,17.8,bg,name="Full trace")
                text(x1,y1,w,11 if w!="ε" else 11.8,BLUE if w=="ε" else
                     RED if w=="αβ" else INK,True,True)
    panel("Ambiguity under serial continuation")
    px=lambda x:310+43*(x-1)
    py=lambda y:116-12.3*(y-5)
    for y in (5,6,7,9,12):
        line((310,py(y)),(439,py(y)),"D7E1E9",.5)
        text(300,py(y),y,8.45,SLATE)
    line((310,24),(310,121),SLATE,.72)
    line((310,121),(443,121),SLATE,.72)
    for x in (1,1.5,2,3,4):
        text(px(x),132,x,8.6,SLATE)
        line((px(x),121),(px(x),124),SLATE,.65)
    for x,y in ((1.5,6),(2,7),(3,9)):
        line((px(x),py(y)),(px(x),121),SLATE if x==2 else LIGHT,.7,dash=True)
    for i,(tag,col) in enumerate((("P",BLUE),("Q",PURPLE))):
        fn=(lambda x: max(6,3*x)) if i else (lambda x: 2*x+3)
        for u,v in ([(1,2),(2,4)] if i else [(1,4)]):
            line((px(u),py(fn(u))),(px(v),py(fn(v))),col,1.67,dash=bool(i),name=tag+" response")
        for x in (1,2):
            a,b = px(x),py(fn(x))
            if i:
                shape(MSO_SHAPE.RECTANGLE,a-2.45,b-2.45,4.9,4.9,WHITE,col,1.1,"Q score")
            else:
                dot((a,b),2.50,col,col,"P score")
        text(451,py(fn(4)),tag,10.9,col,True,True)
    text(451,126,"x",11,INK,False,True)
    save("fig01_switch")


def bypass():
    start(139)
    panel("Column labels")
    heading(3,"a","Original",116)
    heading(149,"b","Silent bypass",144)
    for x,txt in [(126,"ε pair"),(302,"ε pair"),(363,"ε score"),(431,"Maximum")]:
        text(x,8,txt,8.6,SLATE,True)
    for i,(before,after,empty,best,word) in enumerate([("(1, 3)","(2, 3)",5,5,"ε"),
                                                       ("(0, 1)","(1, 1)",2,4,"g")]):
        y=43+58*i
        panel("Original network" if not i else "Network with a leading observed edge")
        for x in (31,186):
            a,_,_,_,b=source(x,y,66,10,2.55,False,2.54)
            text(x+13.6,y-8.7,"α",10,RED,True,True)
            s=(x-24,y) if i else a
            if i:
                edge(s,a,True,2.55)
                dot(s,2.6,INK)
                text(x-13,y-11,"g",10.5,RED,True,True)
            if x==186:
                top=(b[0]-19,y+28)
                edge(s,top,r=2.55,col=TEAL,wt=1.35)
                edge(top,b,r=2.55,col=TEAL,wt=1.35)
                dot(top,2.6,FOAM,TEAL)
        text(126,y,before,9.5,SLATE)
        text(302,y,after,9.5,TEAL,True)
        text(363,y,empty,10.3,BLUE,True)
        text(420,y,word,11.4,BLUE if not i else RED,True,True)
        text(443,y,best,11.4,INK,True)
    save("fig02_bypass")


def cores():
    start(103)
    for i,offset in enumerate((0,239)):
        panel("Silent spine" if i else "Separated silent trees")
        heading(offset+3,"ab"[i],"Silent spine" if i else "Missing gap",175)
        s,a,b,c,t=[(offset+x,y) for x,y in [(15,50),(54,83),(100,50),(150,50),(211,83)]]
        for p,q in ((s,a),(b,c),(c,t)):
            edge(p,q)
        arc(s,c,-32,col=RED)
        line((offset+82.5,20),(offset+82.5,26),RED,1.7,name="Sensor")
        for p,q in ((s,b),(a,c),(a,t)):
            edge(p,q,True,t=.55)
        if i:
            edge(a,b,col=TEAL,wt=1.9)
        for p,name,dy in ((s,"s",-11),(a,"a",11),(b,"b",-11),(c,"c",-11),(t,"t",11)):
            dot(p,3.1,INK if p in (s,t) else WHITE)
            text(p[0],p[1]+dy,name,10.3,INK,False,True)
        text(offset+215,8,"(1, 4)" if i else "(0, 4)",9.3,TEAL if i else BLUE,True,align="right",w=45)
    save("fig05_cores")


def corridor():
    start(124)
    xs=[82,197,312,403]
    panel("Fractions of source-to-sink paths")
    for j,tag in enumerate(("6 / 12","6 / 12","4 / 12")):
        x1,x2=xs[j]+3,xs[j+1]-3
        text((x1+x2)/2,7.8,tag,8.8,SLATE,True)
        line((x1,16),(x2,16),LIGHT,.7)
    text(439,8,"H₁",10,INK,True,True)
    lengths=((3,4),(4,4),(2,2,1))
    for i,(name,marks) in enumerate((("Priority",((2,2),(2,2),(0,0,0))),
                                      ("Correcting",((2,0),(2,0),(2,2,0))))):
        panel(name+" placement")
        y=43+i*54
        text(3,y,"ab"[i],10,INK,True,align="left",w=10)
        text(16,y,name,9.25,INK,True,align="left",w=63)
        col=BLUE if not i else TEAL
        if not i:
            cell(357.5,y,77,44,ICE,name="Three undistinguished arms")
        for j,arms in enumerate(lengths):
            for k,n in enumerate(arms):
                x1,x2=xs[j],xs[j+1]
                yy=y+(-17 if k==0 else 17)
                pts=[(x1,y)]+[(x1+j1*(x2-x1)/n,yy) for j1 in range(1,n)]+[(x2,y)]
                for idx,(a,b) in enumerate(zip(pts,pts[1:])):
                    edge(a,b,idx<marks[j][k],2.6)
                for p in pts[1:-1]:
                    dot(p,2.65)
        for x in xs:
            dot((x,y),3.25,INK)
        text(439,y,3 if not i else 1,13,col,True)
        assert sum(map(sum,marks))==8 and sum(map(sum,lengths))==20
    save("fig07_corridor")


def gap():
    start(115)
    panel("a  Retained endpoints")
    heading(3,"a","A gap between two labels",180)
    cell(95,66,113,82,MIST,name="Gap")
    a,b,c,d,e=source(48,70,94,17,3)
    src,dst=(11,70),(179,70)
    edge(src,a,True)
    edge(e,dst,True)
    dot(src,3.2,INK)
    dot(dst,3.2,INK)
    for p,name,col in [((28,58),"σ",RED),((160,58),"τ",RED),((48,83),"u",INK),((142,83),"v",INK)]:
        text(*p,name,11,col,True,True)
    panel("b  The sum within a gap")
    heading(200,"b","Gap polynomial",118)
    for i in range(4):
        y=28+15*i
        text(212,y,i,8.3,SLATE,True)
        for j in range([1,2,3,3][i]):
            p,q=(227+j*15,y),(242+j*15,y)
            line(p,q,RED if i and not j else SLATE,1.1)
            if i and not j:
                line((234.5,y-3),(234.5,y+3),RED,1.5,name="Sensor")
            if not j:
                dot(p,1.9)
            dot(q,1.9)
        text(300,y,"z" if i else "1",11.5,RED if i else BLUE,True,True)
    line((205,85),(311,85),SLATE,.7)
    text(257,99,"1 + 3z",12,INK,True,True)
    panel("c  Distinct candidates")
    heading(333,"c","Record counts",133)
    text(371,32,"Record",8.5,SLATE,True)
    text(433,32,"(a₀, a₁)",10.1,SLATE,True,True)
    for y,name,pair,col,fill in ((54,"στ","(1, 3)",BLUE,ICE),(82,"σατ","(3, 0)",RED,PEACH)):
        cell(403,y,120,23,fill,name="One record")
        text(371,y,name,12,col,True,True)
        text(433,y,pair,10,col,True)
    save("sf01_gap")


def sharing():
    start(122)
    panel("a  Guard labels")
    heading(3,"a","One guard",110)
    heading(127,"b","Two guards",110)
    for i in (0,1):
        x=4+124*i
        for j,n in enumerate((3,4)):
            y=41+j*33
            for k in range(n):
                dot((x+k*8,y),2.8,BLUE if not j else TEAL,BLUE if not j else TEAL)
            text(x+41,y,"g"+("₁" if not j else "₂"),11.2,SLATE,True,True)
            line((x+35,y+6),(x+47,y-6),RED,1.1,name="Deleted label")
            if i:
                text(x+57,y,"h"+("₁" if not j else "₂"),11.2,INK,True,True)
                line((x+68,y),(x+87,y),SLATE,1,True)
                text(x+99,y,"h"+("₁" if not j else "₂"),11.5,BLUE if not j else TEAL,True,True)
            else:
                line((x+54,y),(x+79,57.5),SLATE,1,True)
        if not i:
            text(x+90,57.5,"ε",13,RED,True,True)
    text(54,103,"7 > F(1) = 6",10,RED,True)
    text(180,103,"3, 4 ≤ F(1)",10,TEAL,True)
    panel("c  Reusable silent paths")
    heading(256,"c","A shared suffix",209)
    cell(393,56,136,67,ICE,name="Common subgraph")
    w,u,v,t=(272,71),(337,71),(394,39),(448,71)
    arc(w,t,-63)
    for p,q in [(w,u),(u,v),(v,t),(u,t)]:
        edge(p,q,col=SLATE if p==w else BLUE)
    for p,name in zip([w,u,v,t],"wuvt"):
        dot(p,3.1,INK if p in (w,t) else WHITE)
        text(p[0],p[1]+10 if p!=v else p[1]+12,name,10.3,INK,False,True)
    text(357,104,"N(u) = 2       N(w) = 1 + N(u) = 3",9.4,BLUE,True)
    save("sf02_sharing")


if __name__ == "__main__":
    switch()
    bypass()
    cores()
    corridor()
    gap()
    sharing()
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    if binary:
        with tempfile.TemporaryDirectory() as profile:
            fonts = Path(profile)/"user"/"fonts"
            fonts.mkdir(parents=True)
            system = Path(os.environ.get("FIG_FONT_DIR","/System/Library/Fonts/Supplemental"))
            for face in ("Times New Roman", "Arial"):
                for font in system.glob(face+"*.ttf"):
                    shutil.copyfile(font,fonts/font.name)
            subprocess.run([binary, "-env:UserInstallation="+Path(profile).resolve().as_uri(),
                            "--headless","--convert-to","pdf","--outdir",str(OUT),
                            *map(str,slides)],check=True)
        for file in slides:
            assert file.with_suffix(".pdf").stat().st_size > 1000
    else:
        print("Open the slides in PowerPoint and export each to PDF.")

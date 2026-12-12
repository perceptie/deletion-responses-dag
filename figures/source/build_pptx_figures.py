#!/usr/bin/env python3
"""Native network drawings. Render the one-slide files with LibreOffice Impress."""
import math
import re
import os
from pathlib import Path
from datetime import datetime, timezone
import shutil
import subprocess
import tempfile

from lxml.etree import SubElement
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Pt

OUT = Path(os.getenv("FIG_OUT_DIR", Path(__file__).resolve().parents[1] / "assets")).resolve()
OUT.mkdir(exist_ok=True, parents=True)
INK, BLUE, RED, TEAL = "152D40", "195581", "A13D1F", "00695F"
GRAY, LIGHT = "526675", "B4C5CF"
rgb = RGBColor.from_string
files = []


def start(h):
    global deck, slide, group
    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(468), Pt(h)
    deck.core_properties.author = "Zixi Wang and Weimin Wu"
    deck.core_properties.comments = ""
    deck.core_properties.last_modified_by = ""
    # Remove the generic thumbnail and slide counts of the library template.
    package = deck.part.package
    for rel in list(package._rels.values()):
        if rel.reltype.endswith(("/thumbnail", "/extended-properties")):
            package.drop_rel(rel.rId)
    stamp = datetime.fromtimestamp(int(os.environ.get("SOURCE_DATE_EPOCH",
                                   Path(__file__).stat().st_mtime)), timezone.utc)
    deck.core_properties.created = deck.core_properties.modified = stamp
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb("FFFFFF")
    group = slide.shapes


def panel(name):
    global group
    shape = slide.shapes.add_group_shape()
    shape.name = name
    group = shape.shapes


def finish(stem):
    target = OUT / (stem + ".pptx")
    deck.core_properties.title = stem
    deck.save(target)
    files.append(target)


def plain(s):
    s.shadow.inherit = False
    style = s._element.find(qn("p:style"))
    if style is not None:
        s._element.remove(style)
    return s


def label(x, y, txt, size=9.2, color=INK, bold=False, italic=False, align="center", w=None):
    # Coordinates denote the vertical centre and the requested alignment point.
    w = w or max(10, size*(len(txt)*.54+1))
    x -= {"left": 0, "center": w/2, "right": w}[align]
    h = size*1.38
    s = plain(group.add_textbox(Pt(x), Pt(y-h/2), Pt(w), Pt(h)))
    s.name = txt
    t = s.text_frame
    t.auto_size = None
    t.margin_top = t.margin_bottom = t.margin_left = t.margin_right = 0
    t.vertical_anchor = MSO_ANCHOR.MIDDLE
    t.word_wrap = False
    p = t.paragraphs[0]
    p.alignment = getattr(PP_ALIGN, align.upper())
    p.space_after = p.space_before = Pt(0)
    for part in re.split("([₁₂])",txt):
        if not part:
            continue
        run = p.add_run()
        run.text = part.replace("₁","1").replace("₂","2")
        f = run.font
        f.name, f.size, f.bold, f.italic = "Times New Roman", Pt(size), bold, italic
        f.color.rgb = rgb(color)
        if part in ("₁","₂"):
            run._r.get_or_add_rPr().set("baseline", "-18000")


def line(p, q, c=INK, width=.88, tip=False, dash=False):
    s = plain(group.add_connector(MSO_CONNECTOR.STRAIGHT, *(Pt(x) for x in (*p, *q))))
    s.line.color.rgb, s.line.width = rgb(c), Pt(width)
    ln = s._element.spPr.get_or_add_ln()
    if dash:
        SubElement(ln, qn("a:prstDash"), val="dash")
    if tip:
        SubElement(ln, qn("a:tailEnd"), type="triangle", w="med", len="med")
    return s


def dot(p, r=3.0, fill="FFFFFF", c=INK):
    x, y = p
    s = plain(group.add_shape(MSO_SHAPE.OVAL,Pt(x-r),Pt(y-r),Pt(2*r),Pt(2*r)))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    s.line.color.rgb, s.line.width = rgb(c), Pt(.95)


def edge(p, q, marked=False, c=None, r=3, t=.49):
    a = math.atan2(q[1]-p[1], q[0]-p[0])
    dx, dy = math.cos(a), math.sin(a)
    stroke = c or (RED if marked else GRAY)
    line((p[0]+r*dx, p[1]+r*dy), (q[0]-(r+.5)*dx, q[1]-(r+.5)*dy),
         stroke, 1.28 if marked or c else .94, True)
    if marked:
        x,y = ((1-t)*u+t*v for u,v in zip(p,q))
        line((x-3.3*dy,y+3.3*dx),(x+3.3*dy,y-3.3*dx),RED,1.7)


def arc(x, xx, y, lift, marked=False):
    """An editable cubic edge. The two endpoints have the same height."""
    y0 = y + math.copysign(2.9, lift)
    s = plain(group.add_shape(MSO_SHAPE.RECTANGLE, Pt(x+1.5), Pt(min(y0,y0+lift)),
                              Pt(xx-x-3), Pt(abs(lift))))
    s.fill.background()
    s.line.color.rgb, s.line.width = rgb(RED if marked else GRAY), Pt(1.25 if marked else 1)
    sp = s._element.spPr
    sp.remove(sp.find(qn("a:prstGeom")))
    geom = SubElement(sp, qn("a:custGeom"))
    sp.remove(geom)
    sp.insert(1,geom)
    for field in ["avLst","gdLst","ahLst","cxnLst"]:
        SubElement(geom,qn("a:"+field))
    path = SubElement(SubElement(geom, qn("a:pathLst")), qn("a:path"),
                      w="10000", h="10000", fill="none")
    def point(obj, u, v):
        SubElement(obj, qn("a:pt"), x=str(u), y=str(v if lift > 0 else 10000-v))
    point(SubElement(path,qn("a:moveTo")),0,0)
    curve = SubElement(path, qn("a:cubicBezTo"))
    for u,v in ((1900,10000),(8100,10000),(10000,0)):
        point(curve,u,v)
    SubElement(sp.get_or_add_ln(),qn("a:tailEnd"),type="triangle",w="med",len="med")
    if marked:
        xmid,ymid = (x+xx)/2,y0+.75*lift
        line((xmid,ymid-3.2),(xmid,ymid+3.2), RED,1.7)


def heading(x, text):
    label(x, 8, text, 10.1, bold=True, align="left", w=min(218,467-x))


def switch():
    start(129)
    panel("Four paths")
    heading(3, "(a)  One monitored link")
    s,u,v,w,t=(15,72),(82,72),(136,45),(136,99),(188,72)
    arc(15,188,72,-60)
    for a,b in [(s,u),(u,v),(v,t),(u,w),(w,t),(u,t)]:
        edge(a,b,a==s)
    for a in (s,u,t,v,w):
        dot(a)
    for p,txt in [(s,"s"),(u,"u"),(t,"t")]:
        label(p[0],p[1]+12,txt,10,italic=True)
    label(47,59,"α",11,RED,True)
    label(101,118,"5 vertices, 7 edges",9,GRAY)
    panel("The two scores")
    heading(223, "(b)  Which record wins?")
    px=lambda x: 249+(x-1)*116
    py=lambda y: 100-(y-2.6)*16
    line((249,21),(249,100))
    line((249,100),(410,100))
    for a in [1,1.5,2]:
        line((px(a),100),(px(a),103))
        label(px(a),110,str(a))
    for b in (3,4,5,6,7):
        line((246,py(b)),(249,py(b)))
        label(238,py(b),str(b))
    label(414,108,"x",10,italic=True)
    for fn,col,txt,offset in [(lambda x:x+3,BLUE,"ε    x + 3",0),(lambda x:3*x,RED,"α    3x",0)]:
        line((249,py(fn(1))),(px(2.3),py(fn(2.3))),col,.85,dash=True)
        for a in (1,2):
            dot((px(a),py(fn(a))),2.25,"FFFFFF",col)
        label(413,py(fn(2.3))+offset,txt,9.8,col,True,align="left",w=54)
    mid = (px(1.5),py(4.5))
    line((mid[0],mid[1]),(mid[0],100),LIGHT,.85,dash=True)
    line((249,py(4)),mid,BLUE,2)
    line(mid,(px(2.3),py(6.9)),RED,2)
    dot(mid,2.3,INK)
    label(329,121,"Weight on exact matches",8.6,GRAY)
    finish("fig01_switch")


def bypass():
    start(112)
    panel("Header")
    for x,name in [(4,"(a)  Without a bypass"),(231,"(b)  With a silent bypass")]:
        heading(x,name)
    for x in (179,375,439):
        label(x,24,"Maximum" if x==439 else "Empty pair",8.7,GRAY)
    for i,(pair,pooled,score) in enumerate([("(1, 3)","(2, 3)","5"),("(0, 1)","(1, 1)","4")]):
        y=48+47*i
        panel("Guarded" if i else "Original")
        for x in (10,234):
            p=(x,y)
            a=(x+39,y)
            q=(x+102,y)
            if i:
                edge(p,a,True)
                label(x+19,y+10,"g",9,RED,True,True)
                dot(p)
            if x>100:
                startx = x if i else a[0]
                mid=((startx+q[0])/2,y-18)
                edge((startx,y),mid)
                edge(mid,q)
                dot(mid,2.7)
            line((a[0],y),(q[0],y),GRAY,1,True)
            box=plain(group.add_shape(MSO_SHAPE.RECTANGLE,Pt(x+56),Pt(y-8),Pt(29),Pt(16)))
            box.fill.solid()
            box.fill.fore_color.rgb = rgb("E9F2F8")
            box.line.color.rgb,box.line.width=rgb(BLUE),Pt(.9)
            label(x+70.5,y,"T",10.5,BLUE,True,True)
            dot(a)
            dot(q)
        label(179,y,pair,10.6,BLUE)
        label(375,y,pooled,10.6,BLUE)
        label(439,y,score,12,RED,True)
    finish("fig02_bypass")


def cores():
    start(129)
    for i,caption in enumerate(["(a)  A gap between two trees","(b)  A silent spine"]):
        panel(caption)
        heading(4+i*239,caption)
        x=[17+239*i+48*k for k in range(5)]
        y=65
        for a,b,h in [(0,3,-49),(0,2,-24),(1,4,49),(1,3,24)]:
            arc(x[a],x[b],y,h,True)
        for j in range(4):
            if i or j!=1:
                edge((x[j],y),(x[j+1],y),c=TEAL if j==1 else None)
        for k,u in enumerate(x):
            dot((u,y))
            label(u+7 if k==3 else u,y+10 if k in (0,2) else y-10,"sabct"[k],9.4,italic=True)
        label(x[2],118,["7 edges       F(x) = max(4, x)","8 edges       F(x) = x + 4"][i],10,BLUE,True)
    finish("fig04_cores")


def corridor():
    start(148)
    for j,(a,b,text) in enumerate([(10,140,"3 and 4 links"),(140,280,"4 and 4 links"),(280,380,"2, 2 and 1 links")]):
        label((a+b)/2,10,text,9,GRAY,True)
    for row,yy in enumerate([48,116]):
        panel("Correcting" if row else "Path priority")
        for k,(a,b,sizes) in enumerate([(10,140,(3,4)),(140,280,(4,4)),(280,380,(2,2,1))]):
            for j,n in enumerate(sizes):
                height=[-22,22,0][j]
                mark=(k<2) if row==0 else ((j==0 and k<2) or (j<2 and k==2))
                path=[(a,yy)]+[(a+(b-a)*i/n,yy+height) for i in range(1,n)]+[(b,yy)]
                for l,(p,q) in enumerate(zip(path,path[1:])):
                    edge(p,q,mark and l<2,r=2.55)
                for p in path[1:-1]:
                    dot(p,2.45)
        for x in (10,140,280,380):
            dot((x,yy),3.1,"E9F2F8")
        label(427,yy-9,["(a) Priority","(b) Correcting"][row],9.5,bold=True,w=78)
        label(427,yy+7,["3 routes","1 route"][row],10,BLUE,True,w=70)
    finish("fig07_corridor")


def sharing():
    start(124)
    panel("Guard deletion")
    heading(3,"(a)  What survives a deletion?")
    for y,words,result in [(42,("g₁","g₂"),"ε"),(93,("g₁ h₁","g₂ h₂"),"")]:
        for k in range(2):
            z=y-10+20*k
            label(24,z,words[k],10.4,RED,True)
            label(62,z,["3 paths","4 paths"][k],9,GRAY)
            edge((86,z),(125,z if result=="" else y),r=0)
            if not result:
                label(139,z,["h₁","h₂"][k],10,BLUE,True)
        if result:
            label(137,y,result,11,BLUE,True)
    label(190,42,"7 > F(1) = 6",9.8,RED,True)
    label(191,93,"Separate",9.6,TEAL,True)
    panel("Shared path counter")
    heading(249,"(b)  Reusing a silent suffix")
    p,u,v,t=(270,73),(326,73),(378,44),(444,73)
    arc(270,444,73,41)
    for a,b in [(p,u),(u,v),(v,t),(u,t)]:
        edge(a,b,c=BLUE if a!=p else None)
    for a,s in [(p,"w"),(u,"u"),(v,"v"),(t,"t")]:
        dot(a)
        label(a[0],a[1]-11 if a!=u else a[1]+10,s,10,italic=True)
    label(356,115,"N(u) = 2        N(w) = 1 + N(u) = 3",9.4,BLUE,True)
    finish("sf01_sharing")


if __name__ == "__main__":
    switch()
    bypass()
    cores()
    corridor()
    sharing()
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    if binary:
        with tempfile.TemporaryDirectory() as profile:
            # Some Impress builds do not see system supplemental fonts.
            fonts = Path(profile) / "user" / "fonts"
            fonts.mkdir(parents=True)
            system = Path(os.getenv("FIG_FONT_DIR", "/System/Library/Fonts/Supplemental"))
            for font in system.glob("Times New Roman*.ttf"):
                shutil.copyfile(font, fonts / font.name)
            subprocess.run([binary, "-env:UserInstallation="+Path(profile).resolve().as_uri(),
                            "--headless", "--convert-to", "pdf", "--outdir", str(OUT),
                            *map(str,files)], check=True)
    else:
        print("Export these editable slides to PDF with PowerPoint or LibreOffice.")

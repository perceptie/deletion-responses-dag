"""Derive the calibration tables independently of generated TeX or plot traces.
Drawing numbers refer to the matching final one-page PDF and must be rechecked if the drawing changes.
Pass the output JSON files to atlas_tool coordinates with --spec --strict --json.
"""
from pathlib import Path
from collections import defaultdict,Counter
import csv,hashlib,statistics as st,math,io,sys,json,zipfile
from fractions import Fraction
import pymupdf as fitz
if not __debug__:raise RuntimeError('Enable assertions')
here=Path(__file__).resolve().parent
src=here.parent
sys.path.insert(0,str(src))
import build
inputs=src/build.journal/'data'
raw=here/'raw'
folder=Path(sys.argv[1]);target=Path(sys.argv[2]);target.mkdir(parents=True,exist_ok=True)
def table(p):
 with p.open(encoding='utf-8-sig',newline='')as q:return list(csv.DictReader(q))
def data(s):return json.loads((inputs/(s+'.json')).read_bytes())
def setup(n):
 global pdf,d,doc,num
 num=n
 pdf=folder/build.spec[str(n)][1]
 doc=fitz.open(pdf)
 d=doc[0].get_drawings()
def axis(pairs,kind='linear'):return dict(kind=kind,ticks=list(pairs))
def t(i,j=0):return (d[i]['rect'][j]+d[i]['rect'][j+2])/2
def ticks(sequence,ids,j=0,kind='linear'):return axis([(a,t(i,j))for a,i in zip(sequence,ids,strict=True)],kind)
def text_ticks(l,u,xmin,xmax,values):
 labels={a[4]:(a[0]+a[2])/2 for a in doc[0].get_text('words')if l<a[1]<u and xmin<a[0]<xmax and a[4].isdigit()}
 return axis([(str(q),labels[str(q)]) for q in values],'category')
def save(*panels):
 p=target/(build.journal+'-'+str(num)+'.json')
 p.write_text(json.dumps(dict(pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),page=1,tolerance_pt=.04,panels=panels),indent=2)+'\n')
 print(p.name,len(panels),'panels',sum(len(v['points']) for a in panels for v in a['series']),'points')
tab=table(raw/'inputs/analysis/pairs.csv')
setup(7)
panels=[]
for j,fam in enumerate(('G1','G2')):
 by=defaultdict(list)
 for z in tab:
    if z['family']==fam and float(z['eta'])==.15:by[int(z['V'])].append(math.log2(int(z['one_priority'])/int(z['one_uniform'])))
 assert all(len(v)==20 for v in by.values())
 pts=[]
 for n,v in sorted(by.items()):
    q1,q2,q3=st.quantiles(v,n=4,method='inclusive')
    pts.append([n,q2,q1,q3])
 line=[21,86][j];x0=[2,68][j]
 y=ticks([-4,0,5,10,15,20],range(8,19,2),1)if not j else ticks(range(0,81,20),range(75,84,2),1)
 panels.append(dict(name=fam+' log2 paired ratios',x=ticks(sorted(by),range(x0,x0+6),0,'log'),y=y,series=[dict(name=fam,line=line,band=line-1,markers=[line+4+4*i for i in range(6)],points=pts)]))
save(*panels)
setup(8)
panels=[]
for j,eta in enumerate([0,.15,.3]):
 vals=sorted((z for z in tab if z['family']=='G1' and z['V']=='132' and float(z['eta'])==eta),key=lambda z:int(z['rep']))
 assert [int(z['rep'])for z in vals]==list(range(20))
 ids=[22,149,274][j];series=[]
 for term,direction,shape,count in [('two',-1,'c',4),('weighted',1,'l',3)]:
    markers=[i for i,t0 in enumerate(d) if 34+68*j<t(i,1)<92+68*j and t(i)>80 and 3.45<t0['rect'].width<4.55 and t0['items'][0][0]==shape and len(t0['items'])==count]
    assert len(markers)==20
    points=[[str(int(z['rep'])+1),float(Fraction(int(z[term+'_priority']),int(z[term+'_uniform'])))]for z in vals]
    item=dict(name=term,markers=markers,points=points,category_offset_pt=direction*.18*18.8)
    if direction==1:item['marker_anchor']=[.5,1.08/(1.08+.78)]
    series.append(item)
 panels.append(dict(name='eta='+str(eta),x=text_ticks(17,21,80,460,range(1,21)),y=ticks([.25,1,4],[ids,ids+2,ids+4],1,'log'),series=series))
save(*panels)

"""Measure this release directly from the exported PDF paths; require a complete --trace build.
Run with Python assertions enabled. Result is JSON on stdout.
"""
from pathlib import Path
import sys,hashlib,json,zipfile,math,re,csv,statistics,itertools,io
from collections import Counter
from fractions import Fraction
import numpy as np
import pymupdf as fitz
from PIL import Image
from scipy.spatial import cKDTree
if not __debug__:raise RuntimeError("Enable Python assertions.")
here=Path(__file__).resolve().parent
src=here.parent
out=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(src))
import build
journal=build.journal
spec=build.spec
paper=src/journal
meta=json.loads((here/'edition.json').read_bytes())
def data(n):return json.loads((paper/'data'/(n+'.json')).read_bytes())
def filepath(n):return out/spec[str(n)][1]
def tracefile(n,name='positions.json'):return out/'trace'/filepath(n).stem/name
def trace(n):return json.loads(tracefile(n).read_bytes())
def page(n):return fitz.open(filepath(n))[0]
def mid(d,i=0):
 r=d['rect'];return (r[i]+r[i+2])/2
def col(d,name='color'):return ''.join(f'{round(v*255):02X}'for v in d[name] or ())
def axis(a,b,va,vb):return lambda v:a+(b-a)*(v-va)/(vb-va)
def vertices(d):
 items=d['items']
 assert all(q[0]=='l'for q in items)
 return np.array([tuple(items[0][1])]+[tuple(q[2])for q in items])
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def spans(p):
 for b in p.get_text("dict",flags=0)['blocks']:
    for l in b.get('lines',[]):
        for s in l['spans']:
            if s['text'].strip():yield s
err=[]
def near(x,y):
 v=float(np.max(np.abs(np.array(x,dtype=float)-np.array(y,dtype=float))))
 assert v<.04,(x,y,v)
 err.append(v)
def check_trace(n,p,draw):
 if not tracefile(n).exists():
    assert (journal,n) in [('IJPR','1'),('IJPR','6'),('ANOR','1'),('ANOR','9')],(journal,n)
    assert tracefile(n,'Fig'+spec[n][0]+'.tex').is_file()
    return {'check':'Native TikZ with generated macros, no Board geometry file. Checked against the source data separately.'}
 tr=trace(n);w,h=tr['w'],tr['h']
 near([p.rect.width,p.rect.height],[w,h])
 expected=[];tags=[]
 for x,y,r,shape in tr['marks']:
    t,b=r,r
    if shape=='^':t,b=1.08*r,.78*r
    if shape=='v':t,b=.78*r,1.08*r
    expected.append([x-r,y-t,x+r,y+b]);tags.append('mark')
 for tag,a in tr['axes'].items():
    l,u,w,h=a['rect_bp']
    X=axis(l,l+w,*a['x']);Y=axis(u+h,u,*a['y'])
    offsets=iter(a.get('cap_offsets_bp',[]))
    for kind,coords in a['points']:
        if kind=='mark':continue
        if kind=='cap':
            dx,dy=next(offsets);x,y=coords[0]
            rect=(X(x)-dx,Y(y)-dy,X(x)+dx,Y(y)+dy)
        else:
            xx,yy=zip(*((X(x),Y(y))for x,y in coords))
            rect=[min(xx),min(yy),max(xx),max(yy)]
        tags.append(kind);expected.append(rect)
 if not expected:return {}
 dt=cKDTree(np.array([list(d['rect'])for d in draw]))
 dist,ii=dt.query(expected,p=np.inf)
 if np.max(dist)>=.04:
    bad=np.where(dist>=.04)[0]
    raise ValueError((journal,n,'mismatch',len(bad),[(tags[i],list(np.round(expected[i],3)),list(np.round(list(draw[ii[i]]['rect']),3))) for i in bad[:2]]))
 return dict(check='Data path and glyph bounds vs PGFPlots export trace. Separate source-data tests below.',objects=dict(Counter(tags)),max_delta_bp=round(float(max(dist)),6),distinct_pdf_paths=len(set(ii)))
def inspect(n):
 fn=filepath(n);pdf=fitz.open(fn);assert len(pdf)==1
 pg=pdf[0];dr=pg.get_drawings()
 runs=pg.get_texttrace()
 assert all(min(c[-1][:2])>=-.1 and c[-1][2]<=pg.rect.width+.1 and c[-1][3]<=pg.rect.height+.1 for run in runs for c in run['chars'] if chr(c[0]).strip()),(journal,n)
 assert pg.rotation==0 and len(dr)>0
 fonts=pg.get_fonts(full=True)
 assert all(f[2]!='Type3'and pdf.extract_font(f[0])[3]for f in fonts)
 names=sorted({f[3].split('+')[-1] for f in fonts})
 assert all('Helvetica' not in name and 'Arial' not in name for name in names)
 if journal=='IJPR':assert any('LMRoman' in name for name in names)
 if journal=='AMC':assert any('TeXGyreTermesX' in name for name in names)
 if journal=='JCAM':assert any('NimbusRomNo9L' in name for name in names)
 assert not pg.get_links()
 assert round(pg.rect.width,3)==round(meta[n]['mm']*72/25.4,3) or abs(pg.rect.width-meta[n]['mm']*72/25.4)<.04
 scal=meta[n]['mm']*72/25.4/pg.rect.width
 ts=list(spans(pg))
 ordinary=[s for s in ts if s['size']*scal>=8]
 small=Counter(s['text'].strip() for s in ts if s['size']*scal<8)
 assert set(small)<=set(meta[n]['scripts']),small
 smallest=min(s['size']for s in ts)*scal
 body=min(s['size']for s in ordinary)*scal
 assert smallest>=6.5 and body*.9>=7.2
 oob=[i for i,d in enumerate(dr)if d['rect'].x0<-.1 or d['rect'].y0<-.1 or d['rect'].x1>pg.rect.width+.1 or d['rect'].y1>pg.rect.height+.1]
 assert not oob,(n,oob)
 widths=[d['width']*scal for d in dr if d['type']in ('fs','s')]
 assert min(widths)>0
 imgs=[];seen=set()
 for i in pg.get_images():
    if i[0]in seen:continue
    seen.add(i[0]);dig=hashlib.sha256(pdf.xref_stream_raw(i[0])).hexdigest()
    if i[8]=='DCTDecode':assert dig in meta[n]['jpegs']
    rr=pg.get_image_rects(i[0])
    imgs.append(dict(size_px=i[2:4],compression=i[8],stream_sha256=dig,decode=pdf.xref_get_key(i[0],'Decode')[1],effective_ppi=[round(min(i[2]*72/(r.width*scal),i[3]*72/(r.height*scal)),2)for r in rr]))
 assert sorted(q['stream_sha256']for q in imgs if q['compression']=='DCTDecode')==meta[n]['jpegs']
 assert sorted(q['stream_sha256'] for q in imgs)==meta[n]['rasters']
 # Open a fresh page for rendering. In MuPDF, inspecting image hashes can cache a decoded color-mapped source at full size.
 png=fn.with_suffix('.png');pix=fitz.open(fn)[0].get_pixmap(dpi=300,alpha=False)
 with Image.open(png) as im:
    assert all(abs(x-300)<.02 for x in im.info['dpi'])
    assert im.size==(pix.width,pix.height)and im.mode=='RGB' and im.tobytes()==pix.samples
 return dict(filename=fn.name,pdf_sha256=hashfile(fn),png_sha256=hashfile(png),mm=meta[n]['mm'],artwork_bp=list(pg.rect)[2:],image_pixels=(pix.width,pix.height),png_dpi=300,png_pixel_match=True,images=imgs,fonts=names,embedded=len(fonts),type3=0,body_pt=round(body,4),body90=round(body*.9,4),min_pt=round(smallest,4),min90=round(smallest*.9,4),under8=dict(small),min_stroke=round(min(widths),5),draw_paths=len(dr),oob_draw=len(oob),trace=check_trace(n,pg,dr))
art={n:inspect(n)for n in spec}
tests={}
p=page(3);dr=p.get_drawings();z=data('runtime')['subset']
X=axis(mid(dr[80]),mid(dr[88]),2,14);pairs={}
for level,idx in zip(sorted({v[0] for v in z}),[91,95,99,103,107,111,113,115],strict=True):
    peaks=[]
    for name,d in [('FPTAS(0.05)',dr[idx]),('FPTAS(0.1)',dr[idx+1])]:
        v,={r[3] for r in z if r[0]==level and r[2]==name}
        near(mid(d),X(math.log2(v)));peaks.append(v)
    near(mid(dr[idx],1),mid(dr[idx+1],1))
    if peaks[0]==peaks[1]:near(mid(dr[idx]),mid(dr[idx+1]))
    else:assert level==4 and peaks==[5,4]and dr[idx]['rect'].x0>dr[idx+1]['rect'].x1
    pairs[level]=peaks
tests['3b_FPTAS_peaks_005_then_01']=pairs
from decimal import Decimal,ROUND_FLOOR,ROUND_CEILING
step=Decimal('.00001')
hi=Decimal('0.42170436').quantize(step,rounding=ROUND_CEILING)
full=next(Decimal(r[-1])for r in data('rates') if r[0]==8);lo=full.quantize(step,rounding=ROUND_FLOOR)
midvalue=2*math.log2(5)/11
assert hi<midvalue<lo and lo<=full
labels=[str(hi),f'{midvalue:.5f}',str(lo)]
assert all(page(5).search_for(label)for label in labels)
tests['5c_certified_labels']=labels
p=page(8);dr=p.get_drawings()
with (paper/'data/continuations.csv').open()as f:
    cont={(r['family'],int(r['V']),float(r['eta']),int(r['rep'])):r for r in csv.DictReader(f) if r.get('r','2')=='2'}
raw={tuple(t[:4]):list(map(Fraction,t[4:]))for t in data('intervals')}
assert len(raw)==len(cont)==720 and set(raw)==set(cont)
full=[sum(l<1<u for l,u,h,w in raw.values()),sum(h<1<w for l,u,h,w in raw.values()),sum((Fraction(cont[k]['fixed_fork'])-1)*(t[2]-1)<0 for k,t in raw.items())]
assert full==[67,19,17]
counts=[];special=[]
for j,idx in enumerate([22,149,274]):
    column=[raw[('G1',132,[0,.15,.3][j],i)]for i in range(20)]
    Y=axis(mid(dr[idx],1),mid(dr[idx+4],1),-2,2)
    links=[q for q in dr if mid(q)>86 and 34+j*68<mid(q,1)<92+j*68 and q['rect'].width<.01 and len(q['items'])==1]
    assert len(links)==20
    flags=[q for q in dr if mid(q)>86 and 28+j*68<mid(q,1)<34+j*68 and 10<q['rect'].width<11]
    hits=flips=forks=0
    for i,((l,u,h,w),d) in enumerate(zip(column,links,strict=True)):
        x=90+i*18.8
        near([mid(d),d['rect'].y0,d['rect'].y1],[x,Y(math.log2(u)),Y(math.log2(l))])
        assert ((d['width']>2)==(l<1<u)) and ((d['dashes']=='[] 0')==(l<1<u))
        assert bool([v for v in flags if abs(mid(v)-x)<.04])==(h<1<w)
        fork=(Fraction(cont['G1',132,[0,.15,.3][j],i]['fixed_fork'])-1)*(h-1)<0
        if fork!=(h<1<w):special.append(('abc'[j],i+1))
        hits+=int(l<1<u);flips+=int(h<1<w);forks+=int(fork)
    counts.append([hits,flips,forks])
assert [sum(c)for c in zip(*counts)]==[50,13,11]and special==[('a',12),('c',4)]
tests['8_bounds_switch_fork']={'all_720':full,'shown_20_per_row':counts,'switch_fork_differ':special,'c4':list(map(str,raw['G1',132,.3,3])),'checked_vertical_ranges':60}

print(json.dumps(dict(paper=journal,art=art,tests=tests,max_test_error_bp=max(err,default=0)),ensure_ascii=False,indent=2))

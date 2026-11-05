"""Restore only schematic Text primitives lost by the native PDF CJK exporter.
Circuit graphics remain the native vector export. Native source and raw PDF are retained.
"""
from pathlib import Path
import fitz,json
R=Path(__file__).resolve().parents[1];p=R/'AI控制器-模块原理图-R2.pdf';raw=R/'AI控制器-R2-原始导出-中文缺字.pdf'
if not raw.exists():raw.write_bytes(p.read_bytes())
d=fitz.open(raw);page=d[0];h=page.rect.height;texts=json.loads((R/'snapshots/text-persistence-verified.json').read_text())['result']['texts']
patches=[]
for t in texts:
 x=t['x']*.72+3.24;y=h-3.24-t['y']*.72;fs=t['fontSize']*.72;lines=t['content'].splitlines();width=(3900-t['x'])*.72 if t['y']==3200 else (1200 if t['y']==850 else 900)*.72
 box=fitz.Rect(x-2,y-fs*3.5,x+width,y+len(lines)*fs*1.65)
 page.add_redact_annot(box,fill=(1,1,1))
 patches.append((x,y,fs,t['content']))
page.apply_redactions(images=0,graphics=0,text=0)
page.insert_font(fontname='cjk',fontfile='/System/Library/Fonts/STHeiti Light.ttc')
for x,y,fs,content in patches:
 page.insert_text((x,y),content,fontname='cjk',fontsize=fs,lineheight=1.5,color=(0,0,0),overlay=True)
d.save(p,garbage=4,deflate=True);print('Chinese text objects embedded:',len(texts))

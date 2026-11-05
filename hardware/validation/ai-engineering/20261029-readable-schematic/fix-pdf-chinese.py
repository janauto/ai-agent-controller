"""Embed CJK labels; retain the original EDA vector circuit and page dimensions."""
from pathlib import Path
import fitz,json
R=Path(__file__).resolve().parent
p=R/'AI控制器-模块原理图-R3.pdf';raw=R/'AI控制器-R3-原始导出-中文缺字.pdf'
if not raw.exists():raw.write_bytes(p.read_bytes())
d=fitz.open(raw);page=d[0];h=page.rect.height
texts=json.loads((R/'final-verified.json').read_text())['result']['texts']
fontfile='/System/Library/Fonts/STHeiti Light.ttc';font=fitz.Font(fontfile=fontfile)
patch=[]
# Remove only exported Text-object glyphs; never paint over nearby circuit geometry.
for block in page.get_text('dict')['blocks']:
 for line in block.get('lines',[]):
  for span in line['spans']:
   if abs(span['size']-15.709091)<.01 or abs(span['size']-7.854546)<.01:
    page.add_redact_annot(fitz.Rect(span['bbox']),fill=None,cross_out=False)
page.apply_redactions(images=0,graphics=0,text=0)
for t in texts:
 x=t['x']*.72+3.24;y=h-3.24-t['y']*.72;fs=t['fontSize']*.72/1.1
 title=t['fontSize']==24 and not t['content'].startswith('AI ')
 patch.append((t,x,y,fs,title))
page.insert_font(fontname='cjk',fontfile=fontfile)
for t,x,y,fs,title in patch:
 for i,line in enumerate(t['content'].splitlines()):
  xx=x-font.text_length(line,fontsize=fs)/2 if title else x
  yy=y-4 if title else y+fs
  page.insert_text((xx,yy+i*fs*1.5),line,fontname='cjk',fontsize=fs,color=(0,0,0),overlay=True)
d.save(p,garbage=4,deflate=True)
check=fitz.open(p);extracted=check[0].get_text()
for t in texts:
 for line in t['content'].splitlines():assert line in extracted,line
check[0].get_pixmap(matrix=fitz.Matrix(1,1)).save(R/'原理图导出预览-R3.png')
print('Embedded all 12 Chinese labels; page',check[0].rect)

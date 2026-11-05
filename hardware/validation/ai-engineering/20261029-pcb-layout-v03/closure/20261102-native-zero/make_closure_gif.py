from pathlib import Path
import json,hashlib,datetime
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).resolve().parent
import argparse
ap=argparse.ArgumentParser();ap.add_argument('--cache');args=ap.parse_args();C=Path(args.cache) if args.cache else None
entries=[('A-TI-native-DRC.png','最小工程复现 U1/U3 匹配警告，24个悬空脚另列'),('05-formal-USB-drift-before.png','正式主板出现差分错误；保留异常现场'),('06-formal-USB-restored-DRC0.png','移除多余线段、重铺并保存重开，主板 DRC 0'),('07-formal-schematic-13-HOLD.png','原理图仍有13个器件匹配警告，继续暂缓发板')]
W,H=1360,850
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',26)
small=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',18)
frames=[];manifest=[]
for i,(name,caption)in enumerate(entries,1):
 source=D/('support-minimal' if name.startswith('A-TI') else '')/name;p=C/name if C else source;im=Image.open(p).convert('RGB');im.thumbnail((W-24,H-145),Image.Resampling.LANCZOS)
 c=Image.new('RGB',(W,H),'#10191f');dr=ImageDraw.Draw(c)
 dr.text((20,12),f'{i}/4  {caption}',font=font,fill='#e7f2f6')
 dr.text((20,53),'2026-11-02  库匹配与 USB 复验 · 真实阶段截图 · 非连续录屏',font=small,fill='#b6cbd6')
 c.paste(im,((W-im.width)//2,92));dr.text((20,H-31),'HOLD：原生零警告未达成；未下单、未焊接、未实测。',font=small,fill='#ffcf8f');frames.append(c)
 manifest.append({'frame':i,'source':('support-minimal/' if name.startswith('A-TI') else '')+name,'caption':caption,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
q=[im.quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)for im in frames]
p=D/'库匹配与USB复验-非连续录屏.gif';q[0].save(p,save_all=True,append_images=q[1:],duration=[4000,4000,4000,6500],loop=0,disposal=2,optimize=False)
strip=Image.new('RGB',(W,H*len(frames)))
for i,im in enumerate(frames):strip.paste(im,(0,i*H))
strip.save(D/'库匹配与USB复验-阶段长图.png')
(D/'closure-frames.json').write_text(json.dumps({'continuous_recording':False,'manufacturing_release_approved':False,'frames':manifest,'gaps':['The C comparison page has native source and DRC proof but no standalone screenshot.','API deletion and copper rebuild were not continuously recorded.','The earlier complete routing reel remains demonstration/PCB-layout-progress-r17.gif; this is a separate closure-stage supplement.','Before-repair UI displayed 0.285 mm while API reported 0.8 mm; both were errors. After repair and reopen both showed no errors.']},ensure_ascii=False,indent=2))
check=Image.open(p);assert check.n_frames==4
for i in range(4):check.seek(i);check.load()
print(json.dumps({'gif':str(p),'frames':4,'bytes':p.stat().st_size,'strip':strip.size},ensure_ascii=False))

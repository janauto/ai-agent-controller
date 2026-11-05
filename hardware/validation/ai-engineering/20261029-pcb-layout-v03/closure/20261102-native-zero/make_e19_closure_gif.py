from pathlib import Path
import json,hashlib,datetime
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).resolve().parent
import argparse
ap=argparse.ArgumentParser();ap.add_argument('--cache');args=ap.parse_args();C=Path(args.cache) if args.cache else None
entries=[('08-E18-formal-before.png','E18：正式主板核对与恢复点'),('09-E18-reopened-matrix.png','E18：符号/封装交叉验证，库警告仍在'),('10-E18-v4193-drc.png','E18：新版界面复验，未消除库匹配问题'),('11-E19-formal-before-pour.png','E19：保存正式板覆铜异常现场'),('12-E19-formal-reopened-DRC0.png','E19：恢复覆铜并重开DRC 0，库警告仍待闭环')]
W,H=1360,850
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',26)
small=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',18)
frames=[];manifest=[]
for i,(name,caption)in enumerate(entries,1):
 source=D/('support-minimal' if name.startswith('A-TI') else '')/name;p=C/name if C else source;im=Image.open(p).convert('RGB');im.thumbnail((W-24,H-145),Image.Resampling.LANCZOS)
 c=Image.new('RGB',(W,H),'#10191f');dr=ImageDraw.Draw(c)
 dr.text((20,12),f'{i}/{len(entries)}  {caption}',font=font,fill='#e7f2f6')
 dr.text((20,53),'2026-11-02  E18/E19 工单与覆铜修复 · 真实阶段截图 · 非连续录屏',font=small,fill='#b6cbd6')
 c.paste(im,((W-im.width)//2,92));dr.text((20,H-31),'HOLD：原生零警告未达成；未下单、未焊接、未实测。',font=small,fill='#ffcf8f');frames.append(c)
 manifest.append({'frame':i,'source':('support-minimal/' if name.startswith('A-TI') else '')+name,'caption':caption,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_mtime_local':datetime.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat()})
q=[im.quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)for im in frames]
p=D/'E18-E19-工单与覆铜复验-非连续录屏.gif';q[0].save(p,save_all=True,append_images=q[1:],duration=[4000,4500,4500,4000,6500],loop=0,disposal=2,optimize=False)
strip=Image.new('RGB',(W,H*len(frames)))
for i,im in enumerate(frames):strip.paste(im,(0,i*H))
strip.save(D/'E18-E19-工单与覆铜复验-阶段长图.png')
(D/'E19-closure-frames.json').write_text(json.dumps({'continuous_recording':False,'manufacturing_release_approved':False,'frames':manifest,'gaps':['非连续录屏；API修改及重建过程没有连续录像。','E18早期无效源串错误未截图，保留原生失败日志。','官方邮件附件另存，不伪装为本机操作截图。','此前PCB-layout-progress-r17.gif保留，本文件仅为本轮阶段补充。']},ensure_ascii=False,indent=2))
check=Image.open(p);assert check.n_frames==len(entries)
for i in range(len(entries)):check.seek(i);check.load()
print(json.dumps({'gif':str(p),'frames':len(entries),'bytes':p.stat().st_size,'strip':strip.size},ensure_ascii=False))

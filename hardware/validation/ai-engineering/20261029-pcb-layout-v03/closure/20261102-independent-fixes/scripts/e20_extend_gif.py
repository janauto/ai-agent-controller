from pathlib import Path
from PIL import Image,ImageSequence
import json,hashlib
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';out=P/'demonstration/PCB-layout-progress-r20.gif';old=P/'demonstration/PCB-layout-progress-r17.gif';new=D/'E20C-真实阶段截图-非连续录屏.gif';frames=[];durations=[];counts=[]
for p in[old,new]:
 im=Image.open(p);counts.append(im.n_frames)
 for f in ImageSequence.Iterator(im):
  q=f.convert('RGB');q.thumbnail((1440,900),Image.Resampling.LANCZOS);canvas=Image.new('RGB',(1440,900),'#101a27');canvas.paste(q,((1440-q.width)//2,(900-q.height)//2));frames.append(canvas.quantize(colors=256));durations.append(f.info.get('duration',1800))
frames[0].save(out,save_all=True,append_images=frames[1:],duration=durations,loop=0,optimize=False,disposal=2);assert Image.open(out).n_frames==sum(counts)
r={'continuous_recording':False,'source_counts':counts,'frame_count':len(frames),'historical_source':'PCB-layout-progress-r17.gif','historical_manifest':'frames-r17.json','latest_source':'../closure/20261102-independent-fixes/E20C-真实阶段截图-非连续录屏.gif','latest_manifest':'../closure/20261102-independent-fixes/E20C-GIF-frames.json','source_sha256':[hashlib.sha256(p.read_bytes()).hexdigest()for p in[old,new]],'output_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'note':'真实阶段截图回放；不是连续录屏。旧阶段保持历史状态，E20C最后12帧更新打样状态。'};(P/'demonstration/frames-r20.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print('total frames',len(frames),'bytes',out.stat().st_size)

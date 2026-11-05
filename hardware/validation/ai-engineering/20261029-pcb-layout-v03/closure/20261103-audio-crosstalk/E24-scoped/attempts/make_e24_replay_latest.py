from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,datetime
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261103-audio-crosstalk');E=P/'E23-layout'
seq=[(P/'evidence/E21-baseline-DRC0-HOLD.png','E21：原生DRC零基线；音频问题未关闭'),(P/'evidence/E22-native-routing-progress.png','E22：自动布线试验；失败现场保留'),(E/'evidence/E23-native-placement-unrouted.png','E23：前侧局部布局；原线路待重做'),(E/'evidence/E23-native-bottom-placement-unrouted.png','E23-F：功放移至背面；仍是双层板'),(E/'evidence/E23-native-G-placement-unrouted.png','E23-G：增益/关断电阻移近；未完成勿打板')]
seq += [(E/'evidence/E23-H19-slot-fixed.png','E23-H19：声孔附近修线（阶段截图）')] if (E/'evidence/E23-H19-slot-fixed.png').exists() else []
seq += [(E/'evidence/E24-before-MIC-BCLK-joint.png','E24：从零 DRC 基线开始小步整改'),(E/'evidence/E24-MIC-local-All0-fit-board.png','E24：麦克风局部改线；原生 All (0)'),(E/'evidence/E24-WS-BCLK-reopened-All0.png','E24：WS 缩短、BCLK 局部修线；重开 All (0)，仍 HOLD')]
seq += [(E/'evidence/E24-amp-fewer-vias-reopened-All0.png','E24：减少功放支路过孔；重开 All (0)，音频仍 HOLD')]
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',25);small=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',19);frames=[];manifest=[]
for i,(p,label)in enumerate(seq):
 im=Image.open(p).convert('RGB');im.thumbnail((1280,1000));frame=Image.new('RGB',(1280,1100),'#151a22');frame.paste(im,((1280-im.width)//2,100));d=ImageDraw.Draw(frame);d.text((24,12),f'{i+1}/{len(seq)}  '+label,font=font,fill='white');d.text((24,52),'真实阶段截图回放 · 非连续录屏 · 缺失操作未补造 · 全程暂缓发板',font=small,fill='#ffd58a');frames.append(frame)
 manifest.append({'frame':i+1,'source':str(p),'source_mtime':datetime.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(),'label':label,'duration_ms':3000})
out=E/'evidence/E21-E24真实阶段回放-非连续录屏.gif';frames[0].save(out,save_all=True,append_images=frames[1:],duration=3000,loop=0,optimize=True)
(E/'evidence/replay-manifest-E24.json').write_text(json.dumps({'kind':'non-continuous native screenshot slideshow','gap':'CUA连接失效期间未捕捉逐次点击；计算轨迹是独立JSON，不冒充原生视频','frames':manifest},ensure_ascii=False,indent=2));print(out)

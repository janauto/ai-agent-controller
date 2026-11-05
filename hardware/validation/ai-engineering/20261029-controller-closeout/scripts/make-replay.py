from pathlib import Path
import json,subprocess,html
R=Path(__file__).resolve().parents[1]
captions=['修改前：USB 供电、电池接口和未使用引脚仍需处理','模块原理图：严格 DRC 通过，0 错误 / 0 警告','原理图转 PCB：在官方变更列表应用器件与网络','转板完成：56 个器件；飞线尚未布线，不可下单','电源模块复查：USB 保护、电池接口与升降压电源','升降压模块近景：核对反馈、滤波和旁路连接']
frames=sorted((R/'screenshots').glob('*.png'));assert len(frames)==len(captions)
(R/'replay-frames.txt').write_text(''.join("file '"+p.relative_to(R).as_posix()+"'\nduration 3\n"for p in frames)+"file '"+frames[-1].relative_to(R).as_posix()+"'\n")
ass='''[Script Info]
ScriptType: v4.00+
PlayResX: 1600
PlayResY: 900
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Heiti SC,30,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,30,30,25,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
for i,c in enumerate(captions):ass+=f'Dialogue: 0,0:00:{i*3:02d}.00,0:00:{(i+1)*3:02d}.00,Default,,0,0,0,,{i+1}/6  {c}\n'
(R/'replay.ass').write_text(ass)
from PIL import Image,ImageDraw,ImageFont
rendered=R/'replay-frames';rendered.mkdir(exist_ok=True)
font=ImageFont.truetype('/System/Library/Fonts/STHeiti Light.ttc',30)
for i,(src,caption)in enumerate(zip(frames,captions)):
 im=Image.open(src).convert('RGB');im.thumbnail((1600,810));canvas=Image.new('RGB',(1600,900),'#101826');canvas.paste(im,((1600-im.width)//2,0));draw=ImageDraw.Draw(canvas);draw.text((35,842),f'{i+1}/6  {caption}',font=font,fill='white');canvas.save(rendered/f'{i:02d}.png')
(R/'replay-video-frames.txt').write_text(''.join(f"file 'replay-frames/{i:02d}.png'\nduration 3\n"for i in range(len(frames)))+f"file 'replay-frames/{len(frames)-1:02d}.png'\n")
subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i','replay-video-frames.txt','-vf','scale=1600:810:force_original_aspect_ratio=decrease,pad=1600:900:(ow-iw)/2:0','-r','20','-t','18','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart','操作快放-18秒.mp4'],cwd=R,check=True)
manifest=[{'image':p.relative_to(R).as_posix(),'caption':c,'captured_mtime':p.stat().st_mtime}for p,c in zip(frames,captions)];(R/'截图快放索引.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
links=['AI控制器-R2-原理图与PCB起点.epro2','AI控制器-R2-分模块审阅册.pdf','BOM-R2.csv','电气连接与转板验收.csv','验收结果.json','操作记录.md']
page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>AI 控制器 · 工程验收与操作回放</title><style>body{max-width:1160px;margin:32px auto;background:#101826;color:#eef3fa;font:16px/1.65 system-ui;padding:0 24px}h1{font-size:32px}a{color:#86ccff}video,img{width:100%;border-radius:12px}section{background:#1a2638;padding:22px;margin:24px 0;border-radius:14px}.cards{display:flex;gap:16px}.cards div{flex:1;padding:18px;background:#23344a;border-radius:10px}button{padding:10px 22px;margin:8px;color:#fff;background:#285f91;border:0;border-radius:8px}.note{color:#f3d4a4}</style><h1>AI 控制器：原理图修复与转板验收</h1><p>2026-10-29 · 嘉立创 EDA 专业版 V4.1.78</p><div class="cards"><div><b>原理图严格 DRC</b><br>0 致命 / 0 错误 / 0 警告</div><div><b>转板一致性</b><br>56 器件 · 244 引脚 · 255 焊盘</div><div><b>独立检查</b><br>21 项通过 · 2 个故障注入测试通过</div></div><p class="note">这是原理图到 PCB 的交接验收，不是成板验收。PCB 仍有 217 条未布线连接；板框、叠层与实物负载待确认，不可直接下单。</p><section><h2>18 秒操作快放</h2><p>由本次真实操作截图制作的阶段快放，非连续屏幕录像。未虚构缺失的中间帧。</p><video controls preload="metadata" src="操作快放-18秒.mp4"></video></section><section><h2>逐帧查看</h2><img id="frame"><p id="caption"></p><button onclick="show(i-1)">上一帧</button><button onclick="show(i+1)">下一帧</button></section><section><h2>交付文件</h2><ul>'''
page+=''.join('<li><a href="'+html.escape(n)+'">'+html.escape(n)+'</a></li>'for n in links)+'</ul></section><script>const frames='+json.dumps(manifest,ensure_ascii=False)+';let i=0;function show(n){i=(n+frames.length)%frames.length;document.getElementById("frame").src=frames[i].image;document.getElementById("caption").textContent=(i+1)+" / "+frames.length+" · "+frames[i].caption}show(0)</script></html>'
(R/'index.html').write_text(page);print('replay 18 seconds; index.html and six actual frames')

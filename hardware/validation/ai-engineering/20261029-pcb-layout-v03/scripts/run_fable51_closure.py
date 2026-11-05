from pathlib import Path
import subprocess,json,datetime,time,hashlib,argparse
P=Path(__file__).resolve().parents[1];R=P/'reports'
prompt='''请用 Claude Fable 5.1 做上一轮独立审查的定点反馈复核，不重做整板审查、不改文件、不放行。实际硬件保持检查点57，13项原生警告仍在，用户不接受豁免。请先读 reports/fable51-independent-review.md、reports/20261101-Fable51反馈处置.md、reports/Fable51补充验收约束.md、reports/fable51-schematic-pcb-net-consistency.json、reports/fable51-primary-source-index.json。主要核对：
1. F5：项目已有 Bosch 原厂 BMI270 DS000-08，第135页表22，txt为 ../20261029-datasheet-audit/数据手册/BMI270.txt 约6930-6983行；当前2/3/10/11悬空是否符合该表？本轮官网PDF SHA与缓存完全相同。
2. F6：sources/Espressif-S3-schematic-checklist-20261101.txt 约839行，官方指南22/33Ω初值是否消除证据缺口？不要凭记忆建议盲换0Ω。
3. F1-F4：补充约束不接受禁用过流保护、不自动提高电池OCP、不以固定电阻替代产品NTC；真实曲线/保护/峰值未冻，不把10k或B示例当实际输入。核查 sources/TI-BQ25180-RevC.txt 相应电气表、TS/MR和表8-18。文档不是固件已实现或实测；这些剩余项仍开放。
4. 原报告声称名称是唯一根因、正当零警告只剩两条路，是否超出证据？副本单因素原生实验尚未做，官方目录修正或真实元数据修正未被排除。不能通过删除SW1-4或改同名隐藏几何实现计数清零。请明确哪些只能作为假设。
5. F7旧备选实体仍在原生altLibs，当前冻结BOM/绑定正确，已明确禁用旧备选；没有宣称原生元数据已删。F8/F9制造公差/外壳和射频仍待真实验证。请审查处置状态是否诚实。
若上述定点处理有实质错误请具体指出并附原文位置；若准确，请说明哪些文档/证据疑点已关闭，哪些仍必须保持开放。用中文，约1000-1800字；别把“反馈复核结束”写成所有门槛已闭环或可发板。只用Read/Glob/Grep，允许读取兄弟工程的现有厂家资料；缺少真实试验就保留，不要求凭空添加。'''
ap=argparse.ArgumentParser();ap.add_argument('--prefix',default='fable51-closure');ap.add_argument('--prompt-file',type=Path);args=ap.parse_args();prefix=args.prefix
assert prefix.replace('-','').isalnum()
if args.prompt_file:prompt=args.prompt_file.read_text()
(R/f'{prefix}-prompt.txt').write_text(prompt)
cmd=['/Users/linxiansheng/.hermes/node/bin/claude','-p','--model','claude-fable-5-1','--output-format','stream-json','--verbose','--tools','Read,Glob,Grep','--allowedTools','Read,Glob,Grep','--permission-mode','dontAsk','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--settings','{"disableAllHooks":true}','--no-chrome','--no-session-persistence','--disable-slash-commands','--max-turns','16','--add-dir',str(P.parent)]
t=time.time();started=datetime.datetime.now(datetime.timezone.utc).isoformat();print('Fable5.1 closure started',started,flush=True)
with (R/f'{prefix}-stream.jsonl').open('w')as out,(R/f'{prefix}-stderr.txt').open('w')as err:r=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,cwd=P)
events=[json.loads(l)for l in (R/f'{prefix}-stream.jsonl').read_text().splitlines()if l.strip()];models=sorted({e['message']['model']for e in events if e.get('type')=='assistant'and e.get('message',{}).get('model')});result=next((e for e in reversed(events)if e.get('type')=='result'),{})
meta={'requested_model':'claude-fable-5-1','assistant_models':models,'model_verified':models==['claude-fable-5-1'],'started_utc':started,'duration_seconds':time.time()-t,'exit_code':r.returncode,'is_error':result.get('is_error'),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'release_authorized':False,'zero_native_warnings_required':True};(R/f'{prefix}-execution.json').write_text(json.dumps(meta,indent=2));(R/f'{prefix}-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(meta,flush=True)
if r.returncode==0 and not result.get('is_error')and meta['model_verified']and result.get('result'):(R/f'{prefix}-review.md').write_text(result['result'])
else:raise RuntimeError('Closure review incomplete or model identity not verified')

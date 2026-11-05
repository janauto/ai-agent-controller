# coding: utf-8
"""Run an explicitly pinned, read-only Fable 5.1 review and retain model provenance."""
from pathlib import Path
import json,subprocess,datetime,hashlib,time
P=Path(__file__).resolve().parents[1];R=P/'reports';I=R/'fable51-input';I.mkdir(exist_ok=True)
s=json.loads((P/'snapshots/r5-r8-final-reopened.json').read_text())['result'];b=json.loads((P/'snapshots/main-r7-r8b-final-reopened.json').read_text())['result']
(I/'schematic-netlist.json').write_text(json.dumps(s['netlist'],ensure_ascii=False,indent=2))
(I/'schematic-pins-and-parts.json').write_text(json.dumps([{'page':pg['page'],'parts':pg['parts'],'drc':pg['drc']}for pg in s['pages']],ensure_ascii=False,indent=2))
(I/'pcb-parts-and-pads.json').write_text(json.dumps(b['devices'],ensure_ascii=False,indent=2))
(I/'source-index.json').write_text(json.dumps({'native_snapshot_sha256':{x:hashlib.sha256((P/x).read_bytes()).hexdigest()for x in ['snapshots/r5-r8-final-reopened.json','snapshots/main-r7-r8b-final-reopened.json','checkpoints/57-main-r7-procurement-r8-20261101.epro2']},'primary_documents':[str(x.relative_to(P))for x in (P/'sources').iterdir()if x.suffix in ['.pdf','.txt','.png'] and any(n in x.name for n in ['TI-','ADI-','ALPS-','Littelfuse','DRV','BQ','TPS','MAX','Coilcraft','USB4105','Yageo','UniOhm'])]},ensure_ascii=False,indent=2))
prompt='''你是被明确指定的 Claude Fable 5.1，独立验证 PACK V0.3 双层主板的当前冻结版本。只读，不修改文件、不启动其他 agent、不执行 git、不批准下单。用户刚明确拒绝封装差异豁免：保留原生零警告要求，暂缓发版。上轮实际主要是 Opus 5.5，不是本模型；不要把旧模型结论当证明。
请从原始网络/器件/焊盘数据和原厂资料开始，独立检查电源/充电/NTC与SW5共享、USB检测与保护、ESP32启动与GPIO约束、音频/马达/IMU、封装脚位/层面/焊盘/钢网、制造追溯及手焊局限。原始数据在 reports/fable51-input/ 下（原生快照精确提取，没有电气删减），source-index.json列原始快照校验值与资料路径。可用 Read/Glob/Grep 查整个当前任务目录，优先证据，不能猜不存在的元件或虚构物理测试。原生工程是检查点57，PCB fee77b071a08564b；双层24x94.5x1.2mm，按键板SW1-4暂停。主板61采购件+4焊线接口。
然后交叉核对 reports/r8-procurement-consistency.json、r8-library-deviations.json、main-r7-r8-connectivity.json、main-r7-r8-copper-audit.json、main-r7-r8-land-pattern-audit.json、main-r7-r8-extended-land-and-paste-audit.json、main-r7-r8-pin-keepout-paste-followup.json、main-r7-r8-export-provenance.json、main-r7-r8-assembly-export-audit.json、main-r7-r8-drill-export-audit.json、main-r7-round5-electrical-calculations.json 与 manufacturing/20261101-main-r7-r8-candidate/ 文件。需要检查旧问题时再读报告20261101-Claude-R8反馈处置.md及既有复审。已知4项Ω单位警告消除，仍13项ATTRMATCHCODE（9主板+4暂停按键），不能关闭规则、删采购编号、改假料号、仅以系统库同名掩盖自建几何或退回错误焊盘。可提出可验证的正当清零路径，但未经原生复测不要声称可行或全局不可能。
交付中文独立报告：1)具体发现（严重级别、准确元件/引脚/网络、原始文件与规格书依据、修复建议）；2)确认项与覆盖局限；3)对13项库警告的实际根因证据、正当解决路线及需要验证的假设；4)按用户零警告要求当前能否发板。区分已证实错误、证据缺口、假设及物理测试待办。对比任何脚位先明确顶/底面和坐标约定。不要以不同模型多次认可当作电气正确证明。无需控制在很短篇幅。'''
(R/'fable51-independent-prompt.txt').write_text(prompt)
cmd=['/Users/linxiansheng/.hermes/node/bin/claude','-p','--model','claude-fable-5-1','--output-format','stream-json','--verbose','--tools','Read,Glob,Grep','--allowedTools','Read,Glob,Grep','--permission-mode','dontAsk','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--settings','{"disableAllHooks":true}','--no-chrome','--no-session-persistence','--disable-slash-commands','--max-turns','45']
t=time.time();started=datetime.datetime.now(datetime.timezone.utc).isoformat();print('Fable5.1 independent review started',started,flush=True)
with (R/'fable51-independent-stream.jsonl').open('w')as out,(R/'fable51-independent-stderr.txt').open('w')as err:r=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,cwd=P)
events=[json.loads(l)for l in (R/'fable51-independent-stream.jsonl').read_text().splitlines() if l.strip()];models=sorted({e['message']['model']for e in events if e.get('type')=='assistant' and e.get('message',{}).get('model')});result=next((e for e in reversed(events)if e.get('type')=='result'),{})
meta={'requested_model':'claude-fable-5-1','assistant_models':models,'model_verified':models==['claude-fable-5-1'],'started_utc':started,'duration_seconds':time.time()-t,'exit_code':r.returncode,'is_error':result.get('is_error'),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'release_authorized':False,'user_requires_zero_native_warnings':True}
(R/'fable51-independent-execution.json').write_text(json.dumps(meta,indent=2));(R/'fable51-independent-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(meta,flush=True)
if r.returncode==0 and not result.get('is_error') and meta['model_verified'] and result.get('result'):(R/'fable51-independent-review.md').write_text(result['result'])
else:raise RuntimeError('Review incomplete or requested model not verified')

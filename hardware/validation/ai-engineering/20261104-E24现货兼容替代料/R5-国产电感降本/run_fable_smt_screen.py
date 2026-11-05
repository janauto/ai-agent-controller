from pathlib import Path
import json,subprocess,datetime,hashlib,time
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R5-国产电感降本')
R=P
prompt=(P/"fable51-smt-screen-prompt.txt").read_text()
cmd=['/Users/linxiansheng/.hermes/node/bin/claude','-p','--model','claude-fable-5-1','--output-format','stream-json','--verbose','--tools','Read,Glob,Grep','--allowedTools','Read,Glob,Grep','--permission-mode','dontAsk','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--settings','{"disableAllHooks":true}','--no-chrome','--no-session-persistence','--disable-slash-commands','--max-turns','12']
t=time.time();started=datetime.datetime.now(datetime.timezone.utc).isoformat();print('Fable5.1 independent review started',started,flush=True)
with (R/'fable51-smt-screen-stream.jsonl').open('w')as out,(R/'fable51-smt-screen-stderr.txt').open('w')as err:r=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,cwd=P)
events=[json.loads(l)for l in (R/'fable51-smt-screen-stream.jsonl').read_text().splitlines() if l.strip()];models=sorted({e['message']['model']for e in events if e.get('type')=='assistant' and e.get('message',{}).get('model')});result=next((e for e in reversed(events)if e.get('type')=='result'),{})
meta={'requested_model':'claude-fable-5-1','assistant_models':models,'model_verified':models==['claude-fable-5-1'],'started_utc':started,'duration_seconds':time.time()-t,'exit_code':r.returncode,'is_error':result.get('is_error'),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'release_authorized':False,'user_requires_zero_native_warnings':True}
(R/'fable51-smt-screen-execution.json').write_text(json.dumps(meta,indent=2));(R/'fable51-smt-screen-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(meta,flush=True)
if r.returncode==0 and not result.get('is_error') and meta['model_verified'] and result.get('result'):(R/'fable51-smt-screen-review.md').write_text(result['result'])
else:raise RuntimeError('Review incomplete or requested model not verified')

# coding: utf-8
"""Actual Claude, read-only electrical release-blocker review; not final routing acceptance."""
from pathlib import Path
import datetime,hashlib,json,subprocess,time
P=Path(__file__).resolve().parents[1];R=P/'reports'
prompt='Claude R8c final focused independent follow-up, read-only no edits no agents. Read reports/claude-main-electrical-r8b-final-review.md, reports/20261101-Claude-R8反馈处置.md and reports/main-r7-r8-pin-keepout-paste-followup.json. Verify closure of your R8b remaining low-cost checks: signed individual SW5-7/U10 pad positions and actual nets; actual GBL ALPS prohibited copper regions; full local paste missing AND extra geometry for15parts including automatic U6/U10/SW/D1. Sources ALPS-SKQGABE010-land.png/circuit.png and TI-TPS3808-land-pattern-37.png available if needed. Tests pass; no PCB/CAM edits sincecheckpoint57;13native match warnings stillremain9main4paused. Rule enabled, allcodesretained, no userapproveddeviation. Please distinguish evidence checks from physicaltest, say whether any concrete release blocker other than stillunapproved13warningstandard remains within reviewed scope, whether nine locked mainboard deviations can be considered for bareboardprototype subjectto userapproval. Do not grant approval or labelzero. Do not invent absolute impossibility of clearingnativewarnings. Chinese <=900chars.'
(R/'claude-main-electrical-r8c-final-prompt.txt').write_text(prompt)
cmd=['/Users/linxiansheng/.hermes/node/bin/claude','-p','--output-format','json','--tools','Read','--allowedTools','Read','--permission-mode','dontAsk','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--settings','{"disableAllHooks":true}','--no-chrome','--no-session-persistence','--disable-slash-commands','--max-turns','12']
started=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.time();print('Claude R8-final started',started,flush=True)
with (R/'claude-main-electrical-r8c-final-raw.json').open('w')as out,(R/'claude-main-electrical-r8c-final-stderr.txt').open('w')as err:
 run=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,cwd=P)
meta=dict(started_utc=started,duration_seconds=time.time()-t,exit_code=run.returncode,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),scope='Electrical design blockers only; not final routing or physical acceptance')
(R/'claude-main-electrical-r8c-final-execution.json').write_text(json.dumps(meta,indent=2));print(meta,flush=True)
if run.returncode==0 and not json.loads((R/'claude-main-electrical-r8c-final-raw.json').read_text()).get('is_error'):
 result=json.loads((R/'claude-main-electrical-r8c-final-raw.json').read_text());(R/'claude-main-electrical-r8c-final-review.md').write_text(result['result']);print('Review saved',flush=True)

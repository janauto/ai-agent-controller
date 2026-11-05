# coding: utf-8
"""Actual Claude, read-only electrical release-blocker review; not final routing acceptance."""
from pathlib import Path
import datetime,hashlib,json,subprocess,time
P=Path(__file__).resolve().parents[1];R=P/'reports'
prompt='Claude R8d focused closure review, read-only no edits no agents. Your R8c only outstanding evidence gap was physical ALPS terminal numbering. Read sources/ALPS-SKQGABE010-dimensions.png (official Dimensions image now explicitly numbers 1 upperleft2 upperright3 lowerleft4 lowerright), sources/ALPS-SKQGABE010-circuit.png, reports/main-r7-r8-pin-keepout-paste-followup.json signed pin rows and final section of reports/20261101-Claude-R8反馈处置.md. Also correct R8c statement U10 pins1,6 diagonal: they are same row oppositeends; TI topdrawing to local source is whole180rotation, topPCB y-positive-up coordinates; no mirroredgeometry. Confirm whether ALPS evidencegap is closed and existing correctgeometry needsnochange. The 13nativeATTRMATCHCODE warnings remain9main4paused, NOT_APPROVED; no rule changes or MPN concealment. No physicaltest. Give concise final scoped disposition: reviewed electrical/land/CAM issues closed or concrete remaining issue; nine frozen mainboard deviations can/cannot be submitted to user for bareprototype acceptance; do notapprove yourself or claimzero. Do not reclassify unsupported hypothetical possibilities as proven defects. Chinese <=650chars.'
(R/'claude-main-electrical-r8d-final-prompt.txt').write_text(prompt)
cmd=['/Users/linxiansheng/.hermes/node/bin/claude','-p','--output-format','json','--tools','Read','--allowedTools','Read','--permission-mode','dontAsk','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--settings','{"disableAllHooks":true}','--no-chrome','--no-session-persistence','--disable-slash-commands','--max-turns','12']
started=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.time();print('Claude R8-final started',started,flush=True)
with (R/'claude-main-electrical-r8d-final-raw.json').open('w')as out,(R/'claude-main-electrical-r8d-final-stderr.txt').open('w')as err:
 run=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,cwd=P)
meta=dict(started_utc=started,duration_seconds=time.time()-t,exit_code=run.returncode,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),scope='Electrical design blockers only; not final routing or physical acceptance')
(R/'claude-main-electrical-r8d-final-execution.json').write_text(json.dumps(meta,indent=2));print(meta,flush=True)
if run.returncode==0 and not json.loads((R/'claude-main-electrical-r8d-final-raw.json').read_text()).get('is_error'):
 result=json.loads((R/'claude-main-electrical-r8d-final-raw.json').read_text());(R/'claude-main-electrical-r8d-final-review.md').write_text(result['result']);print('Review saved',flush=True)

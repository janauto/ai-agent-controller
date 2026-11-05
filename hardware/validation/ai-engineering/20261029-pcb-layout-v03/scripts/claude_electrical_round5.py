"""Actual Claude, read-only electrical release-blocker review; not final routing acceptance."""
from pathlib import Path
import datetime,hashlib,json,subprocess,time
P=Path(__file__).resolve().parents[1];R=P/'reports'
prompt=f'''You are the actual independent Claude electrical reviewer. Read only, do not edit or run agents. Output concise Chinese with evidence citations. Current project {P}.
Read reports/main-r7-r5-electrical-evidence.json (CURRENT PCB netlist/BOM, authoritative), reports/Claude-R3-复核与处置.md and reports/Claude-R4-复核与处置.md. Old main-electrical-review-input-r1.json is obsolete; do NOT use it. Routing of this R7 two-layer 24x94.5x1.2 mm board is still being completed, so this request is electrical design review, NOT final manufacturing or hardware acceptance.
Focus on unresolved concrete electrical release blockers: BQ25180 power path and reset-default USB current, C9 CL21B225KAFNFNE effective input capacitance, D1 SMF5.0A and U9 USBLC6-2SC6 protection voltage coordination, GPIO16/AMP_EN/AMP_SD startup and MAX98357 gain, battery NTC and load-interface semantics. Use exact current part/pin nets in the supplied evidence, and consult local primary-source text files sources/TI-BQ25180-RevC.txt, sources/Littelfuse-SMF-200W.txt, sources/ADI-MAX98357A.txt as necessary. No need to read unrelated placement history. Do not assume capacitor DC-bias curve or unspecified physical battery/load data. D1 leakage is a MAXIMUM, not a minimum. Distinguish confirmed design defects, contingent compliance risks, missing evidence, and physical tests.
For each confirmed blocker give the minimum concrete correction needed before prototype fabrication (component/value/net change or an explicitly enforceable firmware/power-mode restriction), and which cannot be closed with documentation alone. Do not propose a fixed NTC resistor as production protection, an ordinary non-sinking BAT supply while charging, or call an incomplete route a short. Do not claim DRC or hardware tests pass. Explain whether any known issue requires schematic changes rather than just routing. We will independently verify and fix your findings, then submit the actual final board later. Limit about 1800 Chinese characters; cite exact source sections/values supporting each conclusion.
'''
(R/'claude-main-electrical-r5-prompt.txt').write_text(prompt)
cmd=['/Users/linxiansheng/.hermes/node/bin/claude','-p','--output-format','json','--tools','Read','--allowedTools','Read','--permission-mode','dontAsk','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--settings','{"disableAllHooks":true}','--no-chrome','--no-session-persistence','--disable-slash-commands','--max-turns','8']
started=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.time();print('Claude R5 started',started,flush=True)
with (R/'claude-main-electrical-r5-raw.json').open('w')as out,(R/'claude-main-electrical-r5-stderr.txt').open('w')as err:
 run=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,cwd=P)
meta=dict(started_utc=started,duration_seconds=time.time()-t,exit_code=run.returncode,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),scope='Electrical design blockers only; not final routing or physical acceptance')
(R/'claude-main-electrical-r5-execution.json').write_text(json.dumps(meta,indent=2));print(meta,flush=True)
if run.returncode==0:
 result=json.loads((R/'claude-main-electrical-r5-raw.json').read_text());(R/'claude-main-electrical-r5-review.md').write_text(result['result']);print('Review saved',flush=True)

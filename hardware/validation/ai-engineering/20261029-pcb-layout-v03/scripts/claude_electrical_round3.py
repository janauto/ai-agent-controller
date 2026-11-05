"""Run actual read-only Claude review; preserve prompt, raw response and exit status."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import time

task = Path(__file__).resolve().parents[1]
reports = task / 'reports'
prompt = f'''You are the independent third-round reviewer of a real PCB. Output Chinese. Read actual files; never edit files or run an agent. Task directory: {task}
Current user directions: use the current R5 schematic, keep a two-layer 24x94.5x1.2mm main board, pause separate key boards, fix electrical/DRC issues, and make it practical for soldering iron + hot-air hand assembly. The user rejected the former densely clustered placement. Old REV_A requirements are historical.
Actual current evidence is immutable: reports/main-r7-placement-review-evidence.json (all 65 component MPNs, values, pin coordinates and planes); reports/main-r7-manual-assembly-spacing-reopened.json; snapshots/main-r7-spacing-reopened-readback.json only if you need full native source. R7 native PCB UUID fee77b071a08564b. After save/reopen, 161 retained lines/46 vias, 204 connection-error objects and one USB differential mismatch remain, zero clearance errors. The retained lines are NOT a finished new routing. Spacing screening found 40 pairs under 1mm in R6, zero in R7 (union of real body and solder-pad envelopes, same face). 1mm is a project target, not a claimed IPC requirement or proof of hand assembly. No physical test occurred.
Three further capacitor changes are proposed in snapshots/main-r7-cap-orientation-plan.json: C13 to A(19,28.5), rotation180, C15 rotation180, C10 rotation180. Review these explicitly against the actual pin coordinates and escape directions. They are NOT in the immutable current readback. U5 BGA C2 VBAT has adjacent D2 GND; Euclidean capacitor distance alone is not a routing proof.
Primary current manufacturer texts: sources/TI-TPS63001-RevC.txt, sources/TI-DRV2605L-RevD.txt, sources/TI-BQ25180-RevC.txt, sources/ADI-MAX98357A.txt, sources/TI-TPS3808-RevN.txt, sources/Littelfuse-SMF-200W.txt, sources/TI-TPD2E2U06.txt. Read relevant pin/placement/package/layout sections. The lower main A region (local Y<=50.5mm) has 1.5mm height budget, upper A 4.5mm, B generally1.5mm; USB B pocket4mm. U4 moved to A(8.5,42), U6 A(19,33); U8 A(15,64), L1 A(20.8,64); U5 and mechanical USB/microphone/module anchors retained. Full new MCAD/thermal proof remains open; earlier MCAD R2 does not validate new positions.
Review priorities: (1) identify any blocking placement/electrical fault before new routing, including power-cap polarity/rotation, IC-pin escape paths, loop lengths, signal returns and hand access. Balance reasonable hand spacing against low-inductance decoupling; do not declare 1mm sufficient by itself. (2) Identify heat/assembly/inspection limitations of BQ25180 DSBGA, MAX98357A/TPS63001 exposed pads, and low A components below the battery. Which critical solder joints need specific test access? Assess current ground thermal-relief rules from evidence. (3) Give a concrete rerouting sequence, useful mainboard test points, and solder/bring-up order. Keep current functional baseline; separate recommendations requiring an electrical ECO.
Also read reports/claude-main-electrical-r2-review.md and reports/主板R6-电气与布线闭环.md for still-open electrical items. Corrections to prior review: D1 400uA is a maximum leakage at 5V/25C, NOT a minimum; do not claim >=400uA or a guaranteed actual failure at higher V. Correct conclusion is that budget/rating is not guaranteed. Actual sense capacitor is C22=1nF, not C23. PCB was partially routed, never fully unrouted. BQ25180 startup default IINLIM=500mA and USB suspend/pre-enumeration limits, U9 USBLC6 VRM=5.25V, D1 clamp coordination, input-cap effective capacitance, GPIO16/AMP sequencing and J1/L1 library metadata remain open. Schematic amp control is now GPIO16--R20 2.21k--AMP_SD; PCB logical netlist matches this, but R7 copper is still incomplete. Do not repeat a whole-register write suggestion without bit-field preservation.
Return a concise actionable list with severity, confirmed defect vs risk vs missing evidence, exact component/pin and source section, and concrete minimal fixes. State which findings block placement acceptance, routing acceptance or manufacturing release. Do not claim full board acceptance or physical hardware success.
'''
(reports / 'claude-main-electrical-r3-prompt.txt').write_text(prompt)
command = ['/Users/linxiansheng/.hermes/node/bin/claude', '-p', '--output-format', 'json',
           '--tools', 'Read', '--allowedTools', 'Read', '--permission-mode', 'dontAsk',
           '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
           '--settings', '{"disableAllHooks":true}', '--no-chrome',
           '--no-session-persistence', '--disable-slash-commands']
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
t0 = time.time()
print('Claude round 3 started', started, flush=True)
with (reports / 'claude-main-electrical-r3-raw.json').open('w') as out, (reports / 'claude-main-electrical-r3-stderr.txt').open('w') as err:
    run = subprocess.run(command, input=prompt, text=True, stdout=out, stderr=err, cwd=task)
metadata = dict(started_utc=started, duration_seconds=time.time()-t0, exit_code=run.returncode,
                cli='Claude Code 2.1.312', prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                scope='R7 manual-assembly placement and electrical review; routing incomplete; no physical acceptance')
(reports / 'claude-main-electrical-r3-execution.json').write_text(json.dumps(metadata, indent=2))
print(metadata, flush=True)
if run.returncode == 0:
    result = json.loads((reports / 'claude-main-electrical-r3-raw.json').read_text())
    (reports / 'claude-main-electrical-r3-review.md').write_text(result['result'])
    print('Review saved', flush=True)

"""Run actual read-only Claude review; preserve prompt, raw response and exit status."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import time

task = Path(__file__).resolve().parents[1]
reports = task / 'reports'
prompt = f'''You are the independent second-round electrical reviewer of a real PCB. Read actual files, do not edit anything, and output your detailed review in Chinese. Task directory: {task}
The user froze the current R5 schematic as authority. Old REV_A N16R8/external antenna/LSM6DSV16X/PDM/MAX17048/RGB is historical. Current main is ESP32-S3-WROOM-1-N8R8, BMI270, SPH0645 I2S, BQ25180, TPS63001, MAX98357A, DRV2605L. Main PCB must remain two layers, 24x94.5x1.2 mm, solder friendly. Remote key boards are paused.
Read reports/claude-main-electrical-r1-review.md and reports/main-amplifier-schematic-delta.json. Current complete saved-and-reopened 73-component schematic netlist: snapshots/main-u10-reopened-readback.json (result.netlist). The amplifier SD_MODE was always enabled on VSYS; now U1 GPIO16=AMP_EN through R20 2.21k 0.1% to AMP_SD/U4.4. Schematic saved and independently re-read. PCB R6 ECO is NOT complete: snapshots/main-r6-amplifier-import-partial-readback.json. Never infer PCB synchronization from schematic.
U10 timing metadata corrected: CT open 20ms typical, 12-28ms range; 20us is SENSE falling propagation typical. The canonical vendor library still has the erroneous metadata.
Primary manufacturer datasheet texts: sources/TI-BQ25180-RevC.txt, sources/ADI-MAX98357A.txt, sources/TI-TPS3808-RevN.txt, sources/Littelfuse-SMF-200W.txt. The latter is actual old 200W SMF series revised 2020-05-15, not SMF4L. Candidate protection devices NOT adopted yet: sources/TI-TPD1E10B06.txt and sources/TI-TPD2E2U06.txt.
Focus: (1) verify GPIO16+2.21k shutdown, supply sequencing and required firmware clock/enable policy. (2) BQ25180 default IINLIM 500mA and ICHG 10mA: can pre-enumeration 100mA and suspend 2.5mA actually be guaranteed? No invented EN_HIZ register. Read SYS_REG 0xA, charger disable, and actual residual IN consumption. (3) VBUS detector R17=2.21k/R18=243ohm consumes about 2.24mA at 5.5V; assess C23 filtering and 3ms detach requirement. D1 SMF5.0A-T13 has max reverse leakage 400uA at 5V/25C. Quantify budget failure/uncertainty including tolerance and temperature. Calculate feasible divider/RC adjustment range, do not simply scale resistors 10x. (4) USBLC6-2SC6 VRM5.25V versus 5.5V target. Would raising D1 SMF voltage undermine clamp coordination with U9? Evaluate the two TI candidates for leakage, working voltage, clamping, footprints/solderability, and whether U9 and D1 should be replaced together. (5) USB impedance/return paths, charging thermals, harness ESD, J1 and L1 physical footprints remain open; separate missing evidence from proven defect. (6) first-review S13 is baseline-resolved; S3 old C9 discrepancy is historical unless current capacitor violates manufacturer requirements; S14 only current metadata is corrected.
Return a numbered actionable closure list, cite actual files/pages/registers and distinguish confirmed defect, risk, and missing input. State which first-round items are actually closed. No physical test has occurred. Do not equate DRC, source inspection, or calculations with fabrication or hardware acceptance.
'''
(reports / 'claude-main-electrical-r2-prompt.txt').write_text(prompt)
command = ['/Users/linxiansheng/.hermes/node/bin/claude', '-p', '--output-format', 'json',
           '--tools', 'Read', '--allowedTools', 'Read', '--permission-mode', 'dontAsk',
           '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
           '--settings', '{"disableAllHooks":true}', '--no-chrome',
           '--no-session-persistence', '--disable-slash-commands']
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
t0 = time.time()
print('Claude round 2 started', started, flush=True)
with (reports / 'claude-main-electrical-r2-raw.json').open('w') as out, (reports / 'claude-main-electrical-r2-stderr.txt').open('w') as err:
    run = subprocess.run(command, input=prompt, text=True, stdout=out, stderr=err, cwd=task)
metadata = dict(started_utc=started, duration_seconds=time.time()-t0, exit_code=run.returncode,
                cli='Claude Code 2.1.312', prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                scope='Electrical second review; PCB ECO incomplete; no physical/manufacturing acceptance')
(reports / 'claude-main-electrical-r2-execution.json').write_text(json.dumps(metadata, indent=2))
print(metadata, flush=True)
if run.returncode == 0:
    result = json.loads((reports / 'claude-main-electrical-r2-raw.json').read_text())
    (reports / 'claude-main-electrical-r2-review.md').write_text(result['result'])
    print('Review saved', flush=True)

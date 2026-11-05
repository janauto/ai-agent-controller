"""Run actual read-only Claude review; preserve prompt, raw response and exit status."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import time

task = Path(__file__).resolve().parents[1]
reports = task / 'reports'
prompt = f'''You are the actual independent Claude reviewer for a narrowly scoped fourth-round follow-up. Output concise Chinese, about 1200 Chinese characters. Do not edit anything or launch agents. Read only these current files in {task}: reports/main-r7-r4-review-evidence.json and reports/Claude-R3-复核与处置.md. Read reports/main-r7-critical-local-native-audit.json only if needed. No need to reread the full prior datasheets or 1.6 MB native snapshot.
Scope: independently review the concrete R3 fixes and new local routes in the saved/reopened R7 mainboard. The supplied evidence derives from actual native footprints and all current LINE/VIA records, mm coordinates; pad numbers and nets are authoritative. Two layers, hand soldering iron/hot air, current R5 schematic unchanged. Native DRC: 165 connection errors, 1 USB differential error, zero clearance errors. Whole-board routing, release, hardware/thermal/USB acceptance remain OPEN. We seek local-fix review, NOT full board acceptance.
Check: C9/C10/C13/C15/C17/C18 orientation and U5/U8/U4/U6 local escape/return geometry; U8 SW links to L1, EP grounds, U4 gain/shutdown, and U6 outputs through its body to J4. R5.1 is VSYS, NOT GND; U4.2 is at (8.75,43.425), not 9.25. Ordinary copper clearance is ~0.15200122 mm, pour clearance .254 mm; no relaxed rules. Same-net via holes are now checked independently; overlapping redundant C11 ground via removed. R6 remained preserved. Same-face body+pad envelopes have zero pairs below the project's 1 mm screening target; this is NOT a standard or physical soldering proof. Pours are omitted from the compact evidence, so no guarantee of global return topology. R7 proof files and private native project exist locally.
Return: (1) which R3 local changes are confirmed in the given evidence; (2) any new concrete local error, with exact net, pads or line ID/coordinates and minimum actionable correction; distinguish confirmed from risk or missing evidence; (3) items still blocking full acceptance. Verify actual coordinates before asserting a crossing. Do not call an unrouted network a short. Do not infer all supplied references are connected just because local routes exist. Do not propose a fixed NTC resistor as a production substitute or a non-sinking PSU with USB charging enabled. No full redesign or repeated generic checklist. If no new confirmed local error, say so without claiming whole-board pass.
'''
(reports / 'claude-main-electrical-r4-prompt.txt').write_text(prompt)
command = ['/Users/linxiansheng/.hermes/node/bin/claude', '-p', '--output-format', 'json',
           '--tools', 'Read', '--allowedTools', 'Read', '--permission-mode', 'dontAsk',
           '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
           '--settings', '{"disableAllHooks":true}', '--no-chrome',
           '--no-session-persistence', '--disable-slash-commands', '--max-turns', '5']
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
t0 = time.time()
print('Claude round 4 started', started, flush=True)
with (reports / 'claude-main-electrical-r4-raw.json').open('w') as out, (reports / 'claude-main-electrical-r4-stderr.txt').open('w') as err:
    run = subprocess.run(command, input=prompt, text=True, stdout=out, stderr=err, cwd=task)
metadata = dict(started_utc=started, duration_seconds=time.time()-t0, exit_code=run.returncode,
                cli='Claude Code 2.1.312', prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                scope='R7 manual-assembly placement and electrical review; routing incomplete; no physical acceptance')
(reports / 'claude-main-electrical-r4-execution.json').write_text(json.dumps(metadata, indent=2))
print(metadata, flush=True)
if run.returncode == 0:
    result = json.loads((reports / 'claude-main-electrical-r4-raw.json').read_text())
    (reports / 'claude-main-electrical-r4-review.md').write_text(result['result'])
    print('Review saved', flush=True)

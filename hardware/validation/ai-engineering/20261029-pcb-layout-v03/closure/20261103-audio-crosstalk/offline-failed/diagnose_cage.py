from pathlib import Path
s=Path('/tmp/pack-v03-e21-cache/four_net.py').read_text();exec(s.split('for n,u,v,al,bl in [')[0]);a.new=json.loads((a.C/'latest-route-plan.json').read_text())
try:a.route('I2S_BCLK',a.pad('U3',4),a.pad('U1',4))
except Exception as e:print('REVERSE:',e)

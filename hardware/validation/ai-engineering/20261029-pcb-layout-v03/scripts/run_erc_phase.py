#!/usr/bin/env python3
"""Run prepared scripts serially and retain every result; never retry unknown writes."""
import argparse,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('phase',choices=['copy','edit','edit2','import']);args=ap.parse_args()
    for source in sorted((ROOT/'scripts').glob('erc-'+args.phase+'-*.js')):
        output=ROOT/'snapshots'/(source.stem+'.json')
        if output.exists():
            previous=json.loads(output.read_text())
            if previous.get('type')!='result':raise RuntimeError('Review prior failure before proceeding: '+str(output))
            print('Already recorded',source.stem,flush=True);continue
        proc=subprocess.run([sys.executable,str(ROOT/'scripts/eda_request.py'),str(source),str(output)],capture_output=True,text=True)
        print(source.stem,'exit',proc.returncode,flush=True)
        if proc.returncode:print(proc.stdout,proc.stderr);raise SystemExit(proc.returncode)
if __name__=='__main__':main()

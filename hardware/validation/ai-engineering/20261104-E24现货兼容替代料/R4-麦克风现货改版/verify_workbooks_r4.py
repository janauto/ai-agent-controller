from pathlib import Path
import json,shutil,subprocess
from openpyxl import load_workbook
R=next(next(Path('hardware/validation/ai-engineering').glob('20261104-E24*')).glob('R4-*')).resolve();T=Path('/tmp/e24-r4-final-xlsx');(T/'in').mkdir(parents=True,exist_ok=True);(T/'out').mkdir(exist_ok=True);files=list(R.glob('*.xlsx'))
for i,p in enumerate(files):shutil.copy2(p,T/'in'/f'b{i}.xlsx')
args=['/Users/linxiansheng/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice','-env:UserInstallation=file:///tmp/e24-r4-final-lo','--headless','--convert-to','xlsx','--outdir',str(T/'out')]+[str(T/'in'/f'b{i}.xlsx')for i in range(len(files))];subprocess.run(args,check=True,capture_output=True)
reports=[]
for i,p in enumerate(files):
 f=T/'out'/f'b{i}.xlsx';v=load_workbook(f,data_only=True);w=load_workbook(f,data_only=False);n=0
 for ws in w:
  for row in ws:
   for c in row:
    if c.data_type=='f':n+=1;assert v[ws.title][c.coordinate].value is not None and v[ws.title][c.coordinate].data_type!='e'
 if len(v.sheetnames)>1:assert v.worksheets[1]['G34'].value==227.45 and v.worksheets[1]['D34'].value==61
 shutil.copy2(f,p);reports.append({'file':p.name,'formulas':n,'errors':0})
(R/'workbook-final-validation.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));print(reports)

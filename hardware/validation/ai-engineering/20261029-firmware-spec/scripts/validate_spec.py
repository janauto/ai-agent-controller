from pathlib import Path
import json,csv,hashlib,zipfile,re
from lxml import etree
from docx import Document
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parents[5]
OUT=ROOT/'交付/2026-10-29_R2嵌入式开发规格'
RUN=ROOT/'hardware/validation/ai-engineering/20261029-firmware-spec'
checks=[]
def check(label,ok):
    checks.append({'check':label,'passed':bool(ok)})
    assert ok,label
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((OUT/'交付清单.json').read_text())
check('all source hashes unchanged',all(digest(ROOT/x['path'])==x['sha256']for x in m['sources']))
check('all delivery hashes match',all(digest(OUT/x['path'])==x['sha256']for x in m['files']))
s=json.loads((ROOT/'hardware/validation/ai-engineering/20261029-controller-reacceptance/snapshots/schematic.json').read_text())['result']
check('exported netlist exactly matches R2',json.loads((OUT/'附件/原理图网表R2.json').read_text())==s['netlist'])
expected={(c['props']['Designator'],str(pin),p['name'],p['net'])for c in s['netlist']['components'].values()for pin,p in c['pinInfoMap'].items()}
with (OUT/'附件/全器件引脚网络表.csv').open(encoding='utf-8-sig')as f:rows=list(csv.DictReader(f))
actual={(r['位号'],r['物理引脚'],r['引脚名称'],r['网络'])for r in rows}
check('244 logical pin rows independently compared',actual==expected and len(rows)==244)
u=next(c for c in s['netlist']['components'].values()if c['props']['Designator']=='U1')
want={(n,p['net'])for n,p in u['pinInfoMap'].items()if p['net']not in ('','GND','3V3')}
with (OUT/'附件/GPIO接口表.csv').open(encoding='utf-8-sig')as f:g=list(csv.DictReader(f))
check('all 16 connected MCU control signals covered',want=={(r['U1物理引脚'],r['网络名'])for r in g} and len(g)==16)
d=Document(OUT/'AI控制器R2_嵌入式开发需求规格书_v1.0.docx')
check('DOCX GPIO table equals CSV',[[c.text for c in r.cells]for r in d.tables[1].rows][1:]==[list(r.values())for r in g])
z=zipfile.ZipFile(OUT/'AI控制器R2_嵌入式开发需求规格书_v1.0.docx')
check('DOCX archive integrity',z.testzip() is None)
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
check('no unwanted title borders',not etree.fromstring(z.read('word/styles.xml')).xpath('.//w:pBdr',namespaces=ns))
links=[]
for p in OUT.rglob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if not re.match(r'^[a-z]+:',target) and not target.startswith('#'):
            links.append((p.parent/target.strip('<>').split('#')[0]).exists())
check('all packaged Markdown local links resolve',all(links))
native=OUT/'附件/AI控制器-R2-原理图与PCB起点.epro2'
check('native EDA archive integrity',zipfile.ZipFile(native).testzip()is None)
pdf=next((RUN/'qa').glob('*.pdf'));pages=PdfReader(pdf).pages
check('12 rendered document pages',len(pages)==12)
sections=json.loads((RUN/'内容结构.json').read_text())
normalize=lambda x:re.sub(r'\s+','',x)
check('every Chinese chapter title survives render on its own page',all(normalize(sections[i]['title'])in normalize(pages[i].extract_text())for i in range(len(pages))))
check('Chinese body has diverse glyphs on every page',all(len(set(re.findall(r'[\u4e00-\u9fff]',p.extract_text())))>80 for p in pages))
check('rendered PNG for every page',all((RUN/f'qa/page-{i+1}.png').exists()for i in range(len(pages))))
result={'status':'PASS','scope':'document content consistency, source hashes, packaged links, native zip integrity and render structure; not firmware or hardware validation','checks':checks,'visual_review':'separate manual PNG inspection required'}
(RUN/'验证结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('PASS',len(checks),'document checks; 12 pages; 16 MCU signals; 244 logical pins')

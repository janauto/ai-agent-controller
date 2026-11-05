"""Scoped use of project exporter, preserves unrelated pending source changes."""
from pathlib import Path
import importlib.util,json,re,hashlib,sys
from urllib.parse import unquote
root=Path(__file__).resolve().parents[4];out=Path(__file__).resolve().parent;repo=Path('/Users/linxiansheng/Documents/Codex/engineering-lessons-archive')
spec=importlib.util.spec_from_file_location('exporter',root/'scripts/engineering/sync_archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.assert_repository(repo);assert not m.git(repo,'status','--porcelain').strip();assert m.git(repo,'rev-parse','HEAD').strip()==m.git(repo,'rev-parse','origin/main').strip()
selected=[str(p.relative_to(root)) for p in out.glob('*.md')]+['docs/engineering/03-踩坑库.md','docs/engineering/05-接口与待定项.md','docs/engineering/09-项目全程归档与AI-EDA踩坑.md']
sources,files,changes=m.build(root,repo);new=json.loads(files[m.MANIFEST.as_posix()]);prev=json.loads((repo/m.MANIFEST).read_text());chosen={k:v for k,v in files.items() if k in new['files'] and new['files'][k]['source'] in selected}
# Keep other chats' pending index rows local; do not pull their documents into this commit.
scoped_exclusions=[]
for target in list(chosen):
 if target.endswith('/09-项目全程归档与AI-EDA踩坑.md'):
  lines=chosen[target].decode().splitlines(True)
  keep=[];old_lines=(repo/target).read_text().splitlines()
  for line in lines:
   unresolved=False
   for dest in re.findall(r'\]\(([^)]+)\)',line):
    dest=dest.strip('<>')
    if '://' in dest or dest.startswith('#'):continue
    linked=(Path(target).parent/unquote(dest.split('#')[0])).as_posix()
    if not (repo/linked).is_file() and not any((repo/linked).resolve()==(repo/k).resolve()for k in chosen):unresolved=True
   if unresolved:
    assert line.strip() not in old_lines, 'Do not remove archived history'
    scoped_exclusions.append(line.strip())
   else:keep.append(line)
  chosen[target]=re.sub(r'\n{3,}', '\n\n', ''.join(keep)).encode();new['files'][target]['archive_sha256']=m.digest(chosen[target]);new['files'][target]['scoped_exclusion_note']='Unrelated pending task index rows remain local; no associated files exported.'

for k in chosen:prev['files'][k]=new['files'][k]
for source in selected:
 prev['omitted_local_references'].pop(source,None)
 if source in new['omitted_local_references']:prev['omitted_local_references'][source]=new['omitted_local_references'][source]
chosen[m.MANIFEST.as_posix()]=(json.dumps(prev,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
for target,raw in chosen.items():
 if not target.endswith('.md'):continue
 for dest in re.findall(r'\]\(([^)]+)\)',raw.decode()):
  dest=dest.strip('<>')
  if '://' in dest or dest.startswith('#'):continue
  path=(Path(target).parent/unquote(dest.split('#')[0])).as_posix()
  assert (repo/path).is_file() or any((repo/path).resolve()==(repo/k).resolve() for k in chosen),f'bad link {target} {dest}'
report={'selected_sources':selected,'selected_targets':list(chosen),'unrelated_changes_not_exported':[x for x in changes if x not in chosen],'scoped_index_rows_not_exported':scoped_exclusions,'checks':'repository private checked externally; clean and equal origin/main; old hashes, secrets and exported links checked'}
(out/'归档范围.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
if '--apply' in sys.argv:
 lock=repo/'.git/engineering-archive.lock';lock.mkdir()
 try:
  assert m.collect(root)==sources,'source changed'
  for target,raw in chosen.items():
   p=repo/target;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
 finally:lock.rmdir()
 print('Applied selected files only')

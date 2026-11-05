"""Use the project exporter, applying only this task's four Markdown changes.

Unrelated pending source edits are excluded. Preserve their previous manifest
entries and omitted-link records, so partial application remains consistent.
Does not commit or push. Origin/branch, cleanliness, previous hashes and source
limits are checked by the existing project exporter.
"""
import importlib.util, json, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[5]
TASK=Path(__file__).resolve().parents[1]
REPO=Path.home()/'Documents/Codex/engineering-lessons-archive'
spec=importlib.util.spec_from_file_location('exporter',ROOT/'scripts/engineering/sync_archive.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.assert_repository(REPO)
selected={p.relative_to(ROOT).as_posix()for p in TASK.glob('*.md')}
selected.update(p.relative_to(ROOT).as_posix()for pattern in ['03-*.md','09-*.md']for p in (ROOT/'docs/engineering').glob(pattern))
assert len(selected)==4, selected
targets={(m.PREFIX/m.destination(s)).as_posix()for s in selected}
allowed=targets|{m.MANIFEST.as_posix()}
def check_status():
    raw=subprocess.check_output(['git','-C',str(REPO),'status','--porcelain','-z','--untracked-files=all']).decode()
    paths={line[3:]for line in raw.split('\0')if line}
    if paths:
        assert (TASK/'evidence/scoped-archive-plan.json').exists()
        assert paths<=allowed,paths-allowed
check_status()
sources,files,changed=m.build(ROOT,REPO)
new=json.loads(files[m.MANIFEST.as_posix()])
old=json.loads((REPO/m.MANIFEST).read_text())
merged=json.loads(json.dumps(old))
# A source selected by the full exporter may be new in another running task.
# Do not create a link to a file deliberately excluded from this partial export.
mapping={s:m.destination(s)for s in sources if s in selected or (REPO/m.PREFIX/m.destination(s)).is_file()}
chosen={}
for s in selected:
    t=(m.PREFIX/m.destination(s)).as_posix()
    content,skipped=m.render(s,sources[s],ROOT,mapping)
    chosen[t]=content
    merged['files'][t]={'source':s,'source_sha256':m.digest(sources[s]),'archive_sha256':m.digest(content)}
    merged['omitted_local_references'].pop(s,None)
    if skipped:merged['omitted_local_references'][s]=skipped
chosen[m.MANIFEST.as_posix()]=(json.dumps(merged,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
plan={'selected_sources':sorted(selected),'written_targets':sorted(chosen),
      'unrelated_pending_targets_excluded':[t for t in changed if t not in chosen],
      'push_performed':False,'remote_private_verified':False}
(TASK/'evidence/scoped-archive-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
lock=REPO/'.git/engineering-archive.lock';lock.mkdir()
try:
    check_status()
    assert m.collect(ROOT)==sources,'Sources changed during scoped preview'
    for target,content in chosen.items():
        p=REPO/target;p.parent.mkdir(parents=True,exist_ok=True)
        temp=p.with_name(p.name+'.archive-tmp')
        with temp.open('xb')as f:f.write(content)
        temp.replace(p)
    for target,entry in merged['files'].items():
        assert m.digest((REPO/target).read_bytes())==entry['archive_sha256'],target
finally:lock.rmdir()
print(json.dumps(plan,ensure_ascii=False,indent=2))

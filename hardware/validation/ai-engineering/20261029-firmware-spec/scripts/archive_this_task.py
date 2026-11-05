"""Use the standard whitelist renderer, but retain unrelated archive entries."""
import importlib.util,json,sys,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[5]
spec=importlib.util.spec_from_file_location('sync_archive',ROOT/'scripts/engineering/sync_archive.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
repo=Path.home()/'Documents/Codex/engineering-lessons-archive'
source='hardware/validation/ai-engineering/20261029-firmware-spec/操作记录.md'
target=str(m.PREFIX/source)
m.assert_repository(repo)
assert not m.git(repo,'status','--porcelain','--untracked-files=all'),'Archive dirty'
sources,all_files,changes=m.build(ROOT,repo)  # verifies old archive hashes and whitelist
previous=json.loads((repo/m.MANIFEST).read_text())
new=json.loads(all_files[str(m.MANIFEST)])
previous['files'][target]=new['files'][target]
if source in new['omitted_local_references']:
    previous['omitted_local_references'][source]=new['omitted_local_references'][source]
files={target:all_files[target],str(m.MANIFEST):(json.dumps(previous,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()}
for p,e in previous['files'].items():
    b=files[p] if p in files else (repo/p).read_bytes()
    assert m.digest(b)==e['archive_sha256'],p
for link in re.findall(r'\]\(<([^>]+)>\)',files[target].decode()):
    assert (repo/Path(target).parent/link.split('#')[0]).resolve().exists(),link
changed=[p for p,b in files.items()if not (repo/p).exists()or (repo/p).read_bytes()!=b]
print(json.dumps({'scope':changed,'deferred_unrelated_changes':[p for p in changes if p not in files]},ensure_ascii=False,indent=2))
if '--apply' in sys.argv:
    lock=repo/'.git/engineering-archive.lock';lock.mkdir()
    try:
        assert m.collect(ROOT)==sources
        for p in changed:
            dst=repo/p;dst.parent.mkdir(parents=True,exist_ok=True)
            tmp=dst.with_name(dst.name+'.archive-tmp')
            with tmp.open('xb')as f:f.write(files[p])
            tmp.replace(dst)
    finally:lock.rmdir()

#!/usr/bin/env python3
"""Export only this task's seven Markdown files; preserve unrelated archive entries.

Uses the project's existing sanitization/link renderer and limits. Shared index
contains changes from other tasks and is deliberately deferred. No commit/push.
An apply leaves an owned lock for the reviewer to keep through Git completion.
"""
import argparse,copy,importlib.util,json,pathlib,re,subprocess
TASK=pathlib.Path(__file__).resolve().parents[1];ROOT=TASK.parents[3]
spec=importlib.util.spec_from_file_location('archive_exporter',ROOT/'scripts/engineering/sync_archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
# This host's iCloud-backed Git metadata checks can exceed the shared 15 s
# timeout. Preserve every repository/scope check and allow them to complete.
def task_git(repo,*args):
    result=subprocess.run(['git','-C',str(repo),*args],capture_output=True,
                          text=True,errors='replace',timeout=120,check=False)
    if result.returncode:raise ValueError('Git check failed: '+result.stderr.strip())
    return result.stdout.strip()
m.git=task_git
ap=argparse.ArgumentParser();ap.add_argument('--apply',action='store_true');ap.add_argument('--refresh-owned',action='store_true');args=ap.parse_args()
repo=pathlib.Path.home()/'Documents/Codex/engineering-lessons-archive';m.assert_repository(repo)
lock=repo/'.git/engineering-archive.lock'
if args.refresh_owned:
    if not args.apply:raise ValueError('Refresh requires --apply')
    if json.loads((lock/'owner.json').read_text()).get('task')!=str(TASK):raise ValueError('Lock belongs to another task')
    previous=json.loads((TASK/'reports/archive-scope-apply.json').read_text())
    changed=set(filter(None,m.git(repo,'diff','--name-only','-z').split('\0')))
    if not changed.issubset(set(previous['changed_files'])):raise ValueError('Unowned archive changes')
    if m.git(repo,'diff','--cached','--name-only') or m.git(repo,'ls-files','--others','--exclude-standard'):raise ValueError('Staged or untracked archive changes')
elif m.git(repo,'status','--porcelain','--untracked-files=all'):raise ValueError('Archive must be clean')
old=json.loads((repo/m.MANIFEST).read_text());new=copy.deepcopy(old);mapping={v['source']:m.destination(v['source'])for v in old['files'].values()}
selected=['任务归档.md','失败与修复.md','reports/R4电气模型与验证边界.md','reports/双层布局与可焊接性规则.md','reports/布局布线路径记录.md','mechanical-r1/README.md','mechanical-r2/README.md']
# Other review Markdown stays local. Read only the explicitly approved list.
sources={(TASK/f).relative_to(ROOT).as_posix():(TASK/f).read_bytes()for f in selected}
expected={(TASK/f).relative_to(ROOT).as_posix()for f in selected}
if set(sources)!=expected:raise ValueError('Task Markdown scope differs from the seven reviewed files')
for target,entry in old['files'].items():
    path=repo/target;m.assert_no_symlink(path,repo)
    if not path.is_file() or m.digest(path.read_bytes())!=entry['archive_sha256']:raise ValueError('Archive drift: '+target)
mapping.update({s:m.destination(s)for s in sources});files={}
for source,raw in sources.items():
    m.assert_no_symlink(ROOT/source,ROOT)
    if len(raw)>m.MAX_FILE_BYTES or any(re.search(p,raw.decode())for p in m.SECRET_PATTERNS):raise ValueError('Size or credential check failed')
    content,omitted=m.render(source,raw,ROOT,mapping);target=(m.PREFIX/mapping[source]).as_posix()
    files[target]=content;new['files'][target]={'source':source,'source_sha256':m.digest(raw),'archive_sha256':m.digest(content)}
    new['omitted_local_references'].pop(source,None)
    if omitted:new['omitted_local_references'][source]=omitted
total=sum(len(files.get(t,(repo/t).read_bytes() if (repo/t).exists() else b''))for t in new['files'])
if total>m.MAX_TOTAL_BYTES:raise ValueError('Total archive limit exceeded')
files[m.MANIFEST.as_posix()]=(json.dumps(new,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
changed=[t for t,c in files.items()if not(repo/t).exists()or(repo/t).read_bytes()!=c]
summary={'mode':'apply'if args.apply else'preview','changed_files':changed,'selected_sources':sorted(sources),'deferred':'Shared 09 index and other tasks from full preview are excluded to avoid mixing changes','source_hashes':{s:m.digest(v)for s,v in sources.items()}}
if args.apply and changed:
    if not args.refresh_owned:lock.mkdir();(lock/'owner.json').write_text(json.dumps({'task':str(TASK)}))
    for source,raw in sources.items():
        if (ROOT/source).read_bytes()!=raw:raise ValueError('Source changed during export')
    for target in changed:
        path=repo/target;path.parent.mkdir(parents=True,exist_ok=True);m.assert_no_symlink(path,repo);temp=path.with_name(path.name+'.archive-tmp')
        with temp.open('xb')as f:f.write(files[target])
        temp.replace(path)
(TASK/'reports'/('archive-scope-apply.json'if args.apply else'archive-scope-preview.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False,indent=2))

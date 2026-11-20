# -*- coding: utf-8 -*-
"""Install a staged draft (tools/jianying_build_draft.py) into JianYing Pro's draft library on this Mac.

    /usr/bin/python3 tools/jianying_install_mac.py OUT/draft/<name>      # install (JianYing must be quit: Cmd+Q)
    /usr/bin/python3 tools/jianying_install_mac.py --uninstall <name>
- refuses to run while JianYing is open (it rewrites its library on quit);
- copies the folder to ~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/<name> (the sandbox only reaches ~/Movies);
- fills draft_meta_info.json (folder, id, times, duration, every medium registered under draft_materials type 0, otherwise
  JianYing reports missing media) and adds the draft to root_meta_info.json (a timestamped backup is kept next to it).
Only drafts this script installed (marked by 导出说明.json) are ever replaced or removed.
"""
import json
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path.home() / 'Movies/JianyingPro/User Data/Projects/com.lveditor.draft'
ROOT_META = ROOT / 'root_meta_info.json'


def running():
    out = subprocess.run(['pgrep', '-fl', 'Contents/MacOS/VideoFusion-macOS'], capture_output=True, text=True).stdout
    # the menu-bar tray helper (VideoFusion-macOSTrayHelper) keeps running after quit and never touches the draft library
    return [l for l in out.splitlines() if 'TrayHelper' not in l and 'Helper' not in l and 'jianying_install_mac' not in l]


def backup_root_meta():
    if ROOT_META.exists():
        bak = ROOT_META.with_name(f'root_meta_info.json.bak-{time.strftime("%Y%m%d-%H%M%S")}')
        shutil.copy(ROOT_META, bak)
        return bak


def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=width,height,codec_type:format=duration', '-of', 'json', str(path)],
                       capture_output=True, text=True)
    j = json.loads(r.stdout or '{}')
    v = next((s for s in j.get('streams', []) if s.get('codec_type') == 'video'), {})
    return int(float(j.get('format', {}).get('duration', 0) or 0) * 1e6), v.get('width', 0), v.get('height', 0)


def install(stage):
    stage = Path(stage).resolve()
    name = stage.name
    if running():
        sys.exit('剪映正在运行：请先 Cmd+Q 完全退出剪映再安装（剪映退出时会改写草稿库）。\n' + '\n'.join(running()))
    if not (stage / '导出说明.json').exists():
        sys.exit('不是本工具生成的草稿文件夹')
    dst = ROOT / name
    if dst.exists():
        if not (dst / '导出说明.json').exists():
            sys.exit(f'草稿库里已有同名草稿 {name}（不是本工具装的），不覆盖')
        shutil.rmtree(dst)
    shutil.copytree(stage, dst)
    now_s, now_us = int(time.time()), int(time.time() * 1e6)
    info = json.loads((dst / 'draft_info.json').read_text(encoding='utf-8'))
    draft_id = str(uuid.uuid4()).upper()
    meta = json.loads((dst / 'draft_meta_info.json').read_text(encoding='utf-8'))
    mats = []
    for f in sorted((dst / '素材').iterdir()):
        kind = {'.mov': 'video', '.mp4': 'video', '.png': 'photo', '.jpg': 'photo', '.wav': 'music', '.mp3': 'music'}.get(f.suffix.lower())
        if not kind:
            continue
        dur, w, h = probe(f)
        if kind == 'photo':
            dur = 10_800_000_000
        mats.append({'create_time': now_s, 'duration': dur, 'extra_info': f.name, 'file_Path': str(f), 'height': h, 'id': str(uuid.uuid4()),
                     'import_time': now_s, 'import_time_ms': now_us, 'item_source': 1, 'md5': '', 'metetype': kind,
                     'roughcut_time_range': {'duration': -1, 'start': -1}, 'sub_time_range': {'duration': -1, 'start': -1}, 'type': 0, 'width': w})
    for group in meta['draft_materials']:
        if group['type'] == 0:
            group['value'] = mats
    meta.update({'draft_fold_path': str(dst), 'draft_root_path': str(ROOT), 'draft_name': name, 'draft_id': draft_id,
                 'draft_json_file': str(dst / 'draft_info.json'), 'tm_draft_create': now_us, 'tm_draft_modified': now_us,
                 'tm_duration': info.get('duration', 0), 'draft_cover': ''})
    (dst / 'draft_meta_info.json').write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    bak = backup_root_meta()
    root = json.loads(ROOT_META.read_text(encoding='utf-8')) if ROOT_META.exists() else {'all_draft_store': [], 'draft_ids': 0, 'root_path': str(ROOT)}
    root['all_draft_store'] = [e for e in root['all_draft_store'] if e.get('draft_name') != name]
    entry = {'cloud_draft_cover': False, 'cloud_draft_sync': False, 'draft_cloud_last_action_download': False, 'draft_cloud_purchase_info': '',
             'draft_cloud_template_id': '', 'draft_cloud_tutorial_info': '', 'draft_cloud_videocut_purchase_info': '', 'draft_cover': '',
             'draft_fold_path': str(dst), 'draft_id': draft_id, 'draft_is_ai_shorts': False, 'draft_is_cloud_temp_draft': False,
             'draft_is_invisible': False, 'draft_is_web_article_video': False, 'draft_json_file': str(dst / 'draft_info.json'), 'draft_name': name,
             'draft_new_version': '', 'draft_root_path': str(ROOT), 'draft_timeline_materials_size': sum(f.stat().st_size for f in (dst / '素材').iterdir()),
             'draft_type': '', 'draft_web_article_video_enter_from': '', 'streaming_edit_draft_ready': True, 'tm_draft_cloud_completed': '',
             'tm_draft_cloud_entry_id': -1, 'tm_draft_cloud_modified': 0, 'tm_draft_cloud_parent_entry_id': -1, 'tm_draft_cloud_space_id': -1,
             'tm_draft_cloud_user_id': -1, 'tm_draft_create': now_us, 'tm_draft_modified': now_us, 'tm_draft_removed': 0,
             'tm_duration': info.get('duration', 0)}
    root['all_draft_store'].insert(0, entry)
    root['draft_ids'] = len(root['all_draft_store'])
    ROOT_META.write_text(json.dumps(root, ensure_ascii=False), encoding='utf-8')
    missing = [m['file_Path'] for m in mats if not Path(m['file_Path']).exists()]
    print(json.dumps({'installed': str(dst), 'materials': len(mats), 'missing': missing, 'root_meta_backup': str(bak) if bak else None},
                     ensure_ascii=False, indent=1))


def uninstall(name):
    if running():
        sys.exit('剪映正在运行：请先 Cmd+Q 退出')
    dst = ROOT / name
    if not (dst / '导出说明.json').exists():
        sys.exit('不是本工具装的草稿，不删除')
    backup_root_meta()
    trash = Path.home() / '.Trash' / f'{name}-{time.strftime("%Y%m%d-%H%M%S")}'
    shutil.move(str(dst), str(trash))      # to the Trash, not deleted: can still be put back
    print('moved to', trash)
    root = json.loads(ROOT_META.read_text(encoding='utf-8'))
    root['all_draft_store'] = [e for e in root['all_draft_store'] if e.get('draft_name') != name]
    root['draft_ids'] = len(root['all_draft_store'])
    ROOT_META.write_text(json.dumps(root, ensure_ascii=False), encoding='utf-8')
    print('removed from the draft list:', name)


if __name__ == '__main__':
    if sys.argv[1] == '--uninstall':
        uninstall(sys.argv[2])
    else:
        install(sys.argv[1])

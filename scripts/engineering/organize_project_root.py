"""Archive loose historical inputs, preserving bytes and a reversible move map."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = 'archive/20260908-id01-research'
RECORD = ROOT / 'docs/engineering/项目档案/20261030-目录整理'
NAMES = ['design-brief.md', 'design-prompts.md', 'research-market.md',
         'research-controllers.md', 'research-ergonomics.md',
         'research-ergonomic-variants.md', 'AI键盘-ID01-六视图.png',
         'AI键盘-ID01-握持交互.png']
MOVES = {name: ARCHIVE + '/' + name for name in NAMES}
MOVES.update({name: 'scripts/research/' + name
              for name in ['build_review_pdf.py', 'fetch-product-shots.py']})


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(apply=False):
    assert not (RECORD / 'migration-manifest.json').exists(), 'Already migrated'
    originals = {}
    for source, target in MOVES.items():
        assert (ROOT / source).is_file(), source
        assert not (ROOT / target).exists(), target
        originals[source] = (ROOT / source).read_bytes()
    edits = {}
    name = 'build_review_pdf.py'
    text = originals[name].decode()
    assert 'BASE = Path(__file__).resolve().parent' in text
    text = text.replace('BASE = Path(__file__).resolve().parent',
                        'BASE = Path(__file__).resolve().parents[2]')
    for source in ['research-controllers.md', 'research-ergonomics.md']:
        text = text.replace('BASE / "' + source + '"',
                            'BASE / "' + MOVES[source] + '"')
    edits[MOVES[name]] = text.encode()
    name = 'fetch-product-shots.py'
    text = originals[name].decode()
    assert 'ROOT = os.path.dirname(os.path.abspath(__file__))' in text
    text = text.replace('ROOT = os.path.dirname(os.path.abspath(__file__))',
                        "ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))")
    text = text.replace('python3 fetch-product-shots.py',
                        'python3 scripts/research/fetch-product-shots.py')
    edits[MOVES[name]] = text.encode()
    for source in ['00-交付说明.md', 'docs/engineering/README.md']:
        originals[source] = (ROOT / source).read_bytes()
        text = originals[source].decode()
        for old, new in MOVES.items():
            text = text.replace('](' + old + ')', '](' + new + ')')
            text = text.replace('`' + old + '`', '`' + new + '`')
        edits[source] = text.encode()
    report = {'created_utc': datetime.now(timezone.utc).isoformat(),
              'scope': '10 root files only; native CAD, active projects and prior packaged archives retain their paths.',
              'moves': [{'source': a, 'target': b, 'original_sha256': digest(originals[a]),
                         'bytes': len(originals[a])} for a, b in MOVES.items()],
              'edited': list(edits), 'applied': apply}
    if not apply:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    RECORD.mkdir(parents=True, exist_ok=True)
    # Backup only edited text; moved historical sources retain their exact bytes.
    for source in ['build_review_pdf.py', 'fetch-product-shots.py',
                   '00-交付说明.md', 'docs/engineering/README.md']:
        backup = RECORD / 'before' / source
        assert not backup.exists()
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(originals[source])
    for source, target in MOVES.items():
        destination = ROOT / target
        destination.parent.mkdir(parents=True, exist_ok=True)
        (ROOT / source).rename(destination)
        assert digest(destination.read_bytes()) == digest(originals[source])
    for target, data in edits.items():
        (ROOT / target).write_bytes(data)
    for entry in report['moves']:
        entry['current_sha256'] = digest((ROOT / entry['target']).read_bytes())
        entry['content_changed'] = entry['current_sha256'] != entry['original_sha256']
    assert all(not x['content_changed'] for x in report['moves'][:len(NAMES)])
    (RECORD / 'migration-manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({'applied': True, 'moved': len(MOVES),
                      'historical_files_byte_identical': len(NAMES), 'manifest': str(RECORD / 'migration-manifest.json')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    run(parser.parse_args().apply)

#!/usr/bin/env python3
"""Build a scoped engineering archive. Default is preview; --apply writes files.

Never commits, pushes, installs tools, or executes archived CAD scripts. The AI
reviews the resulting diff and performs Git synchronization under project rules.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REPOSITORY = "janauto/-"
PREFIX = Path("projects/ai-controller")
MANIFEST = PREFIX / "archive-manifest.json"
MAX_FILE_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 5 * 1024 * 1024
PATTERNS = (
    "AGENTS.md",
    ".agents/skills/hardware-ai-engineering/SKILL.md",
    "docs/engineering/**/*.md",
    "docs/AI硬件全流程-KiCad-FreeCAD-Rhino调研-2026-09-08.md",
    "docs/CAD操作案例库-个人Mac使用建议-2026-09-08.md",
    "scripts/engineering/*.py",
    "hardware/validation/ai-engineering/**/*.md",
)
SECRET_PATTERNS = (
    r"\bgh[pousr]_[A-Za-z0-9]{20,}\b",
    r"\bgithub_pat_[A-Za-z0-9_]{20,}\b",
    r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b",
    r"\bAKIA[0-9A-Z]{16}\b",
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
)
LINK = re.compile(r"(!?)\[([^\]]*)\]\((<[^>]+>|[^\s)]+)\)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True,
        text=True, errors="replace", timeout=15, check=False,
    )
    if result.returncode:
        raise ValueError("Git check failed: " + result.stderr.strip())
    return result.stdout.strip()


def assert_repository(repo):
    if Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
        raise ValueError("Archive path must be the dedicated Git repository root")
    remote = git(repo, "remote", "get-url", "origin")
    if remote not in (f"https://github.com/{REPOSITORY}.git", f"https://github.com/{REPOSITORY}", f"git@github.com:{REPOSITORY}.git"):
        raise ValueError("Unexpected archive origin; refusing to write")
    if git(repo, "symbolic-ref", "--short", "HEAD") != "main":
        raise ValueError("Archive must be on main; do not write a detached or other branch")


def assert_no_symlink(path, boundary):
    current = path
    while current != boundary:
        if current.is_symlink():
            raise ValueError("Symlink refused: " + str(path))
        if current == current.parent:
            raise ValueError("Path escapes boundary")
        current = current.parent


def destination(relative):
    if relative == "AGENTS.md":
        return "PROJECT-AGENTS.md"
    if relative.startswith(".agents/skills/"):
        return relative.replace(".agents/skills/", "skills/", 1)
    return relative


def collect(root):
    paths = set()
    for pattern in PATTERNS:
        paths.update(root.glob(pattern))
    data = {}
    for path in sorted(paths):
        assert_no_symlink(path, root)
        if not path.is_file():
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("File exceeds archive limit: " + str(path.relative_to(root)))
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        if any(re.search(pattern, text) for pattern in SECRET_PATTERNS):
            raise ValueError("Possible credential in " + str(path.relative_to(root)) + "; content not printed")
        data[path.relative_to(root).as_posix()] = raw
    for required in ("AGENTS.md", ".agents/skills/hardware-ai-engineering/SKILL.md", "docs/engineering/README.md"):
        if required not in data:
            raise ValueError("Required source missing: " + required)
    if sum(map(len, data.values())) > MAX_TOTAL_BYTES:
        raise ValueError("Selected sources exceed archive size limit")
    return data


def render(relative, raw, root, mapping):
    text = raw.decode("utf-8")
    omitted = []
    if relative.endswith(".md"):
        def rewrite(match):
            image, label, target = match.groups()
            target = target.strip("<>")
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("#"):
                return match.group(0)
            path_part, separator, anchor = target.partition("#")
            linked = Path(path_part)
            if not linked.is_absolute():
                linked = root / Path(relative).parent / linked
            linked = linked.resolve()
            try:
                source = linked.relative_to(root).as_posix()
            except ValueError:
                source = str(linked).replace(str(Path.home()), "${HOME}")
            if source in mapping and not image:
                new = Path(os.path.relpath(mapping[source], Path(mapping[relative]).parent)).as_posix()
                return f"[{label}](<{new}{separator}{anchor}>)"
            omitted.append(source)
            return f"{label}（本地资料，未纳入此备份）"
        text = LINK.sub(rewrite, text)
        # Canonicalize only empty EOF lines in the generated Markdown copy.
        # Original bytes and their source_sha256 remain unchanged; preserve
        # intentional Markdown hard-break spaces inside the document.
        text = text.rstrip("\r\n") + "\n"
    # Keep machine names out of prose and old local snapshots; no credentials
    # are read from gh, configuration files, keychains or environment variables.
    text = text.replace(str(root), "${PROJECT_ROOT}").replace(str(Path.home()), "${HOME}")
    if relative == "AGENTS.md":
        text = "> 这是项目指令的备份，仅供查阅/恢复，不是归档仓库的执行入口。\n\n" + text
    return text.encode("utf-8"), sorted(set(omitted))


def build(root, repo):
    sources = collect(root)
    mapping = {key: destination(key) for key in sources}
    files, entries, omitted = {}, {}, {}
    for source, raw in sources.items():
        content, skipped = render(source, raw, root, mapping)
        target = (PREFIX / mapping[source]).as_posix()
        files[target] = content
        entries[target] = {"source": source, "source_sha256": digest(raw), "archive_sha256": digest(content)}
        if skipped:
            omitted[source] = skipped

    manifest_path = repo / MANIFEST
    assert_no_symlink(manifest_path, repo)
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text())
        for target, entry in previous["files"].items():
            candidate = Path(target)
            if candidate.is_absolute() or ".." in candidate.parts or not candidate.is_relative_to(PREFIX):
                raise ValueError("Invalid path in previous manifest")
            existing = repo / candidate
            assert_no_symlink(existing, repo)
            if not existing.is_file() or digest(existing.read_bytes()) != entry["archive_sha256"]:
                raise ValueError("Archive changed outside exporter: " + target + "; reconcile before overwriting")
            if target not in entries:
                files[target] = existing.read_bytes()
                entries[target] = {**entry, "retained_missing_source": True}

    if sum(map(len, files.values())) > MAX_TOTAL_BYTES:
        raise ValueError("Archive including retained files exceeds size limit")
    manifest = {
        "schema_version": 1, "project_id": "ai-controller", "repository": REPOSITORY,
        "mode": "local_to_private_archive", "files": entries,
        "omitted_local_references": omitted,
        "excluded": ["CAD binaries", "videos/images", "raw JSON/logs", "credentials", "unselected project files"],
    }
    files[MANIFEST.as_posix()] = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    files[(PREFIX / "README.md").as_posix()] = (
        "# AI 控制器工程档案\n\n"
        "这是本地项目的选择性备份，原始工程仍在项目目录。\n\n"
        "- [工程工作台](docs/engineering/README.md)\n"
        "- [踩坑库](docs/engineering/03-踩坑库.md)\n"
        "- [持续更新与同步规则](docs/engineering/07-持续更新与同步规则.md)\n"
        "- [工程 Skill 备份](skills/hardware-ai-engineering/SKILL.md)\n"
        "- [来源与 SHA-256 清单](archive-manifest.json)\n\n"
        "未归档的本地链接已标明，不代表原文件缺失；CAD 模型、视频和原始日志不在本库。\n"
        "PROJECT-AGENTS.md 与 skills/ 仅作恢复材料，不自动接入 CAD。\n"
    ).encode()
    changed = []
    for target, content in files.items():
        path = repo / target
        assert_no_symlink(path, repo)
        if not path.exists() or path.read_bytes() != content:
            changed.append(target)
    return sources, files, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--archive", type=Path, default=Path.home() / "Documents/Codex/engineering-lessons-archive")
    parser.add_argument("--apply", action="store_true", help="Write previewed scope into a clean dedicated clone")
    args = parser.parse_args()
    root, repo = args.project_root.expanduser().resolve(), args.archive.expanduser().resolve()
    try:
        assert_repository(repo)
        sources, files, changed = build(root, repo)
        if args.apply and changed:
            lock = repo / ".git/engineering-archive.lock"
            lock.mkdir()
            try:
                if git(repo, "status", "--porcelain", "--untracked-files=all"):
                    raise ValueError("Archive has uncommitted files; review them before applying")
                if collect(root) != sources:
                    raise ValueError("Sources changed during preview; rerun")
                for target in changed:
                    path = repo / target
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = path.with_name(path.name + ".archive-tmp")
                    with temporary.open("xb") as stream:
                        stream.write(files[target])
                    temporary.replace(path)
            finally:
                lock.rmdir()
        print(json.dumps({
            "mode": "apply" if args.apply else "preview",
            "repository": REPOSITORY, "selected_sources": len(sources),
            "archive_bytes": sum(map(len, files.values())),
            "changed_files": changed, "committed": False, "pushed": False,
        }, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print("Archive stopped: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

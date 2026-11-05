#!/usr/bin/env python3
"""Inspect CAD prerequisites without launching GUIs or modifying projects.

Uses only the Python standard library. JSON on stdout is an inventory, not a
CAD/MCP readiness verdict. Unknown or unavailable probes remain explicit.
"""

import argparse
import datetime
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess


def probe(argv, cwd=None):
    try:
        result = subprocess.run(
            [str(arg) for arg in argv], cwd=cwd, capture_output=True,
            text=True, errors="replace", timeout=8, check=False,
        )
        return {
            "ok": result.returncode == 0,
            "exit_code": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "exit_code": None, "error": str(exc)}


def application_records():
    patterns = {
        "KiCad": ["KiCad/KiCad.app", "KiCad.app"],
        "FreeCAD": ["*FreeCAD*.app"],
        "Rhino": ["*Rhino*.app"],
    }
    records = {}
    for name, globs in patterns.items():
        matches = []
        for base in [Path("/Applications"), Path.home() / "Applications"]:
            if not base.is_dir():
                continue
            for pattern in globs:
                for app in sorted(base.glob(pattern)):
                    try:
                        with (app / "Contents/Info.plist").open("rb") as stream:
                            info = plistlib.load(stream)
                        matches.append({
                            "path": str(app),
                            "version": info.get("CFBundleShortVersionString") or None,
                            "build": info.get("CFBundleVersion") or None,
                        })
                    except (OSError, ValueError, plistlib.InvalidFileException) as exc:
                        matches.append({"path": str(app), "error": str(exc)})
        records[name] = {
            "status": "found" if matches else "not_found_in_default_locations",
            "installations": matches,
        }
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--kicad-cli", type=Path, help="Explicit executable path, if installed elsewhere")
    args = parser.parse_args()
    root = args.project_root.expanduser().resolve()
    if not root.is_dir():
        parser.error("--project-root must name an existing directory")

    apps = application_records()
    candidates = []
    if args.kicad_cli:
        candidates = [args.kicad_cli.expanduser().resolve()]
    else:
        candidates.extend(
            Path(item["path"]) / "Contents/MacOS/kicad-cli"
            for item in apps["KiCad"]["installations"]
        )
        if shutil.which("kicad-cli"):
            candidates.append(Path(shutil.which("kicad-cli")))
    cli = next((p for p in candidates if p.is_file() and os.access(p, os.X_OK)), None)
    cli_report = {"path": str(cli) if cli else None, "status": "not_found_in_checked_paths"}
    if cli:
        cli_report = {"path": str(cli), "status": "probed", "version": probe([cli, "--version"])}
        for name, command, flags in [
            ("erc", ["sch", "erc", "--help"], ["--format", "--severity-all", "--exit-code-violations"]),
            ("drc", ["pcb", "drc", "--help"], ["--format", "--severity-all", "--schematic-parity", "--refill-zones", "--exit-code-violations", "--save-board"]),
        ]:
            result = probe([cli, *command])
            help_text = result.get("stdout", "") + result.get("stderr", "")
            cli_report[name] = {
                **result,
                "flags_present": {flag: (flag in help_text) if result["ok"] else None for flag in flags},
            }

    memory = probe(["/usr/sbin/sysctl", "-n", "hw.memsize"]) if platform.system() == "Darwin" else {"ok": False, "error": "Memory probe only implemented for macOS"}
    raw_memory = memory.get("stdout", "")
    memory_bytes = int(raw_memory) if memory["ok"] and raw_memory.isdigit() else None
    disk = shutil.disk_usage(root)
    git = probe(["git", "rev-parse", "--show-toplevel"], cwd=root)
    report = {
        "schema_version": 1,
        "observed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "project_root": str(root),
        "system": platform.system(),
        "system_version": platform.mac_ver()[0] or platform.release(),
        "process_architecture": platform.machine(),
        "memory_bytes": memory_bytes,
        "memory_probe": memory,
        "disk_bytes": {"total": disk.total, "used": disk.used, "free": disk.free},
        "applications": apps,
        "executables": {name: shutil.which(name) for name in ["python3", "uvx", "codex", "git"]},
        "kicad_cli": cli_report,
        "git_root_probe": git,
        "mcp_connections": "not_tested",
        "cad_edit_save_reopen": "not_tested",
        "product_validation": "not_tested",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

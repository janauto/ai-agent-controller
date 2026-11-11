#!/usr/bin/env python3
"""把各档位的构建结果汇总到 reports/builds.json，并把每份构建日志的警告行和结尾摘到 reports/build-logs/。

构建日志由下面的命令产生（构建目录和完整日志都在 iCloud 之外）：
  PEN_PROFILE=<档位> tools/idf.sh build > ~/.cache/ai-pen-p1/build-<档位>.log 2>&1; echo "exit=$?" >> 同一个文件
这个脚本只读日志和产物，不构建。没有日志的档位记为“未构建”，不会写成通过。
"""
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache/ai-pen-p1"
PROFILES = ["bringup", "link", "micpoc", "ble"]
NOTES = {
    "bringup": "点亮档",
    "link": "联调档（默认）",
    "micpoc": "联调档 + 麦克风常开 POC，只烧台架板",
    "ble": "无线档：仅编译通过，未在实物上验证",
}


def summarize(profile):
    log = CACHE / f"build-{profile}.log"
    out = {"profile": profile, "note": NOTES[profile],
           "command": ("" if profile == "link" else f"PEN_PROFILE={profile} ") + "tools/idf.sh build"}
    if not log.exists():
        return {**out, "status": "未构建"}
    text = log.read_text(errors="replace")
    lines = text.splitlines()
    m = re.search(r"^exit=(\d+)$", text, re.M)
    exit_code = int(m.group(1)) if m else None
    warnings = [l for l in lines if "warning:" in l]
    errors = [l for l in lines if re.search(r"\berror:", l)]
    out.update({"status": "成功" if exit_code == 0 else "失败", "exit": exit_code, "warnings": len(warnings),
                "errors": len(errors), "log_mtime": datetime.fromtimestamp(log.stat().st_mtime).isoformat(timespec="seconds")})
    m = re.search(r"aipen_p1\.bin binary size (0x[0-9a-f]+) bytes\. Smallest app partition is (0x[0-9a-f]+) bytes\. "
                  r"(0x[0-9a-f]+) bytes \((\d+)%\) free", text)
    if m:
        out.update({"app_bytes": int(m.group(1), 16), "app_partition_bytes": int(m.group(2), 16), "app_free_percent": int(m.group(4))})
    m = re.search(r"Bootloader binary size (0x[0-9a-f]+) bytes", text)
    if m:
        out["bootloader_bytes"] = int(m.group(1), 16)
    binary = CACHE / f"build-{profile}/aipen_p1.bin"
    if exit_code == 0 and binary.exists():
        out["app_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
        out["app_path"] = str(binary)
    sizes = [l for l in lines if "binary size" in l]
    keep = warnings + errors + sizes + ["…"] + lines[-12:]
    excerpt = ROOT / "reports/build-logs" / f"{profile}.txt"
    excerpt.parent.mkdir(parents=True, exist_ok=True)
    excerpt.write_text(f"# {out['command']}\n# 完整日志 {log}（{len(lines)} 行）；下面是全部警告/错误行、固件大小行和最后 12 行\n" + "\n".join(keep) + "\n")
    return out


def main():
    idf = subprocess.run(["git", "-C", str(Path.home() / "esp-idf"), "describe", "--tags"], text=True, capture_output=True).stdout.strip()
    results = [summarize(p) for p in PROFILES]
    report = {"scope": "只证明能编译链接出固件；没有烧录，没有在实物上运行", "idf": idf, "target": "esp32s3", "builds": results}
    (ROOT / "reports/builds.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    for r in results:
        size = f"{r['app_bytes']} 字节，分区剩余 {r['app_free_percent']}%" if "app_bytes" in r else "-"
        print(f"{r['status']}  {r['profile']:<8} 警告 {r.get('warnings', '-')}  {size}")
    return 0 if all(r["status"] == "成功" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

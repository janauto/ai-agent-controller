"""Use the installed Claude CLI to produce the local, offline HTML document.

Authentication stays with Claude CLI. This runner does not read credentials.
Logs are local execution evidence, not remote-archive inputs.
"""

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workdir", type=Path, default=Path("/Users/linxiansheng/CodexLocal/AI项目管理HTML-20261110"))
    parser.add_argument("--cli", type=Path, default=Path("/Users/linxiansheng/.hermes/node/bin/claude"))
    args = parser.parse_args()
    work = args.workdir.resolve()
    brief = work / "Claude-HTML设计任务书.md"
    required = [brief, work / "事实底稿与编导指南.md", work / "素材目录.json", work / "里程碑数据-20261027历史快照.json"]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    prompt = brief.read_text() + "\n\n本轮明确使用 CLI；请立即读取当前目录事实底稿与目录，开始完整实现。只写本目录。素材统计以JSON为准：89项、89个不同原件SHA。禁止创建工作树、git初始化、提交或外发。无需等待用户审批排版选择。先完整交付，再做检查。\n"
    command = [str(args.cli), "-p", "--model", "claude-opus-5-5", "--effort", "high", "--safe-mode",
               "--output-format", "stream-json", "--verbose", "--tools", "Read,Write,Edit,Glob,Grep,Bash",
               "--allowedTools", "Read,Write,Edit,Glob,Grep,Bash(python3 *),Bash(node *),Bash(ls *)",
               "--permission-mode", "dontAsk", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
               "--no-chrome", "--no-session-persistence", "--disable-slash-commands", "--max-turns", "90"]
    start = time.time()
    models = set()
    result = {}
    metadata = {"requested_model": "claude-opus-5-5", "started": dt.datetime.now(dt.timezone.utc).isoformat(),
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "working_directory": str(work),
                "input_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in required}}
    print("Claude CLI frontend generation started", flush=True)
    with (work / "Claude-CLI-stream.jsonl").open("w") as log, (work / "Claude-CLI-stderr.txt").open("w") as err:
        proc = subprocess.Popen(command, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=err, text=True)
        proc.stdin.write(prompt)
        proc.stdin.close()
        for line in proc.stdout:
            log.write(line)
            log.flush()
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "assistant":
                message = event.get("message", {})
                if message.get("model"):
                    models.add(message["model"])
                for part in message.get("content", []):
                    if part.get("type") == "text":
                        print(part.get("text", "")[:1800], flush=True)
                    elif part.get("type") == "tool_use":
                        print("Tool:", part.get("name"), flush=True)
            elif event.get("type") == "result":
                result = event
                print(event.get("result", "")[:5000], flush=True)
        code = proc.wait()
    metadata.update({"exit_code": code, "duration_seconds": round(time.time() - start, 2),
                     "assistant_models": sorted(models), "model_verified": models == {"claude-opus-5-5"},
                     "is_error": result.get("is_error"), "num_turns": result.get("num_turns")})
    (work / "Claude-CLI-execution.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
    (work / "Claude-CLI-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(metadata, ensure_ascii=False), flush=True)
    if code or result.get("is_error") or not metadata["model_verified"]:
        raise SystemExit("Claude execution incomplete or requested model unverified; inspect local evidence.")


if __name__ == "__main__":
    main()

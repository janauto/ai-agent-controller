#!/usr/bin/env python3
"""从嘉立创取回一个导出文件：export_file.py <文档UUID> '<返回 File 的 JS 表达式>' <本地输出路径>

文件经桥接以 base64 传回并落盘，同时打印大小和 sha256，便于留档。
"""
import base64, hashlib, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
doc, expr, out = sys.argv[1:4]
code = """const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '%s') throw new Error('wrong doc');
const file = await (%s);
if (!file) throw new Error('no file');
const bytes = new Uint8Array(await file.arrayBuffer()); let binary = '';
for (let i = 0; i < bytes.length; i += 32768) binary += String.fromCharCode(...bytes.subarray(i, i + 32768));
return {name: file.name, size: file.size, type: file.type, base64: btoa(binary)};""" % (doc, expr)
r = json.loads(subprocess.run(["python3", str(HERE / "bridge.py"), "-"], input=code, capture_output=True, text=True).stdout or "{}")
if not r.get("success"):
    print("失败：", json.dumps(r, ensure_ascii=False)[:500]); sys.exit(1)
data = base64.b64decode(r["result"]["base64"])
Path(out).parent.mkdir(parents=True, exist_ok=True)
Path(out).write_bytes(data)
print(f"{out}  原名 {r['result']['name']}  {len(data)} 字节  sha256 {hashlib.sha256(data).hexdigest()[:16]}…")

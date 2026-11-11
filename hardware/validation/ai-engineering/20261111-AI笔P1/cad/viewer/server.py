#!/usr/bin/env python3
"""AI 笔三维查看页的本地服务：静态文件 + 接收页面回传的渲染帧。

/            viewer/ 下的页面
/out/        ../out 里的 STL 与 parts.json
/three/      主仓库 prototype/node_modules/three（本机已有，不走外网）
POST /frame?name=xxx.png   把请求体存到 过程素材/render/
"""
import http.server, os, re, sys, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 预览服务进程读不了 iCloud 目录（macOS 权限），所以实际运行时把页面、STL、three 同步到临时目录，
# 用环境变量或同级目录指过去；渲染帧也先落在临时目录，再拷回 过程素材/render。
OUT = Path(os.environ.get("OUT_DIR", HERE.parent / "out"))
RENDER = Path(os.environ.get("RENDER_DIR", HERE.parent / "render" if (HERE.parent / "render").exists() else HERE.parent.parent / "过程素材" / "render"))
THREE = Path(os.environ.get("THREE_DIR", HERE.parent / "three" if (HERE.parent / "three").exists() else "/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/prototype/node_modules/three"))
RENDER.mkdir(parents=True, exist_ok=True)


class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = urllib.parse.unquote(urllib.parse.urlparse(path).path)
        for prefix, root in (("/out/", OUT), ("/three/", THREE)):
            if p.startswith(prefix):
                return str((root / p[len(prefix):]).resolve())
        return str((HERE / p.lstrip("/")).resolve()) if p != "/" else str(HERE / "index.html")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        name = urllib.parse.parse_qs(u.query).get("name", [""])[0]
        if u.path != "/frame" or not re.fullmatch(r"[A-Za-z0-9_\-./]+\.(png|jpg|json)", name) or ".." in name:
            self.send_error(400); return
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        dst = RENDER / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8897
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()

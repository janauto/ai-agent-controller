#!/usr/bin/env python3
"""Open the offline prototype through a loopback-only HTTP entry point."""
import argparse
import hashlib
import http.server
from pathlib import Path
import urllib.error
import urllib.request
import webbrowser


HTML = Path(__file__).resolve().parent.parent / "desktop-loop.html"


class PrototypeHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path not in ("/", "/desktop-loop.html"):
            self.send_error(404)
            return
        content = HTML.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)


def serves_current_file(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            content = response.read(2_000_000)
        return hashlib.sha256(content).digest() == hashlib.sha256(HTML.read_bytes()).digest()
    except (OSError, urllib.error.URLError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8879)
    parser.add_argument("--no-open", action="store_true", help="Only serve; do not open a browser")
    args = parser.parse_args()
    if not HTML.is_file():
        parser.error("缺少 desktop-loop.html，请先在 prototype 目录运行 npm run build:mouse")
    url = "http://127.0.0.1:{}/desktop-loop.html".format(args.port)
    if serves_current_file(url):
        print("原型服务已就绪：" + url, flush=True)
        if not args.no_open:
            webbrowser.open(url)
        return
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), PrototypeHandler)
    except OSError:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PrototypeHandler)
    url = "http://127.0.0.1:{}/desktop-loop.html".format(server.server_port)
    print("打开原型：" + url, flush=True)
    print("保持本窗口开启；按 Control+C 停止预览。", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

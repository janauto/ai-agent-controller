"""把 AI画板十日记.src.html 中的 {{xxx.jpg}} 换成 素材/xxx.jpg 的 data URI，输出可单独打开/发布的 AI画板十日记.html。"""
import base64, pathlib, re, sys
d = pathlib.Path(__file__).resolve().parent
src = (d / "AI画板十日记.src.html").read_text(encoding="utf-8")
def rep(m):
    p = d / "素材" / m.group(1)
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()
out = re.sub(r"\{\{([\w\-.]+\.jpg)\}\}", rep, src)
assert "{{" not in out
(d / "AI画板十日记.html").write_text(out, encoding="utf-8")
print(len(out) // 1024, "KB")

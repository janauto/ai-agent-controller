"""把 out/web/v03k_mesh.json 嵌进 v03k_assembly_web.html，生成单文件 out/web/V03K试装动画.html。

运行：python3 build_web_v03k.py（先跑 export_web_v03k.py）。只用标准库。
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'out' / 'web'
tpl = (HERE / 'v03k_assembly_web.html').read_text(encoding='utf-8')
data = (OUT / 'v03k_mesh.json').read_text(encoding='utf-8').replace('</', '<\\/')
assert tpl.count('/*__MESH__*/') == 1
html = tpl.replace('/*__MESH__*/', data)
dst = OUT / 'V03K试装动画.html'
dst.write_text(html, encoding='utf-8')
print(dst, round(len(html.encode()) / 1e6, 2), 'MB')

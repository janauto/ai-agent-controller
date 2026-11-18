"""把 out/web/key_mesh.json 嵌进 key_assembly_web.html，生成单文件 out/web/键模块装配3D.html。

运行：python3 build_web.py（先跑 export_web.py）。只用标准库。
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'out' / 'web'
tpl = (HERE / 'key_assembly_web.html').read_text(encoding='utf-8')
data = (OUT / 'key_mesh.json').read_text(encoding='utf-8').replace('</', '<\\/')
assert tpl.count('/*__MESH__*/') == 1
html = tpl.replace('/*__MESH__*/', data)
dst = OUT / '键模块装配3D.html'
dst.write_text(html, encoding='utf-8')
print(dst, round(len(html.encode()) / 1e6, 2), 'MB')

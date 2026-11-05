import pathlib, json, zipfile, hashlib, re, datetime
p = pathlib.Path(__file__).parent
with zipfile.ZipFile(p/'AI控制器v0.1-C9修订.epro2') as z:
    assert z.testzip() is None
    print('Archive entries:',len(z.namelist()))
a=json.loads((p/'before.json').read_text())['result']['netlist']['components']
b=json.loads((p/'reopened-verified.json').read_text())['result']
c=b['netlist']['components']
assert set(a)==set(c)
assert all(a[k]['pinInfoMap']==c[k]['pinInfoMap'] for k in a)
assert [k for k in a if a[k]!=c[k]]==['gge19']
assert b['passed'] and b['drc']==[]
v={'components':len(c),'pins':sum(len(x['pinInfoMap']) for x in c.values()),'changed_components':['gge19'],'all_pin_networks_unchanged':True,'drc_pass':True,'identity':b['identity'],'c9':c['gge19']['props']}
(p/'verification-summary.json').write_text(json.dumps(v,ensure_ascii=False,indent=2))
t=p/'任务归档.md'
s=t.read_text().replace('状态：C9已替换并保存；刷新后最终复验进行中。','状态：已完成限定范围；C9已替换保存，整页刷新后独立回读和DRC复验通过。')
s=s.replace('最终刷新后回读、截图、工程包及校验清单待补。','[刷新后复验](reopened-verified.json)、[机器检查摘要](verification-summary.json)、[C9局部真实画布](修改后-C9局部.png)、[最终原生图页](重开后-P1.esch)、[原生工程包](AI控制器v0.1-C9修订.epro2)、[文件校验值](文件校验.json)均已保存。工程包ZIP完整性检查通过；其中PCB快照不能当作其他进行中布板工作的最终版本。')
s=s.replace('私有白名单文字归档待执行；原生源、JSON、规格书和图片仅保留本地。','归档预览发现指定私有归档副本已有另一任务的PACK V0.3、共享索引和manifest暂存改动，为避免混入而保留待同步；本轮未提交或推送。原生源、JSON、规格书和图片仅保留本地。')
s+='\n## 最终验收\n\n56器件、244引脚；仅C9属性变化，所有引脚网络逐项一致。C9仍为1脚VBUS_FUSED、2脚GND；坐标1250/1480、角度270°、位号、唯一ID、符号及封装保持原状。整页刷新后值4.7uF、采购编号C90057、制造商编号GRM188R61E475KE11D正确，原理图DRC=[]/true。没有改C10、C11或PCB。\n\n真实截图捕捉时间见对应JSON的timestamp和文件mtime。缩放后同次截图仍得到全景，随后独立截图得到C9局部，沿用EDA-003的分开更新与回读教训；非连续录屏。归档辅助脚本初次通过长shell命令运行出现UTF-8解析错误，未执行任何写入，改为落盘脚本后验证。\n'
t.write_text(s)
root=pathlib.Path.cwd()
i=root/'docs/engineering/09-项目全程归档与AI-EDA踩坑.md'
s=i.read_text()
row='| 10-29 C9输入电容修订 | [任务与验收](../../hardware/validation/ai-engineering/20261029-c9-capacitance-fix/任务归档.md) | 新工程AI控制器v0.1，C9由1µF/C5673改为4.7µF/C90057；56器件/244引脚网络保持，刷新后DRC通过；PCB物料同步及实物验证未覆盖 |\n\n'
if '10-29 C9输入电容修订' not in s:s=s.replace('## AI EDA 踩坑登记',row+'## AI EDA 踩坑登记',1)
s=s.replace('同文档单写入者 | R3 连接选择脚本','同文档单写入者；新旧工程图页UUID可能相同，必须同时校验parentProjectUuid | R3 连接选择脚本')
i.write_text(s)
items={x.name:{'bytes':x.stat().st_size,'sha256':hashlib.sha256(x.read_bytes()).hexdigest(),'mtime':datetime.datetime.fromtimestamp(x.stat().st_mtime).astimezone().isoformat()} for x in p.iterdir() if x.is_file() and x.name!='文件校验.json'}
(p/'文件校验.json').write_text(json.dumps(items,ensure_ascii=False,indent=2))
for href in re.findall(r'\]\(([^)]+)\)',t.read_text()):
    if '://' not in href:assert (t.parent/href).exists(),href
print('Verified:',v['components'],v['pins'],'all links and evidence present')

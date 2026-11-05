# coding: utf-8
import json,hashlib,shutil
import check_geometry as g
from pathlib import Path
P=Path(__file__).resolve().parents[1];F=P/'manufacturing/20261101-main-r7-r8-candidate'
a=json.loads((P/'reports/r8-procurement-consistency.json').read_text());board=json.loads((P/'snapshots/main-r7-r8b-final-reopened.json').read_text())['result'];sch=json.loads((P/'snapshots/r5-r8-final-reopened.json').read_text())['result'];parts={x['component']['designator']:x['component'] for pg in sch['pages'] for x in pg['parts']}
refs=a['remaining_warning_refs'];r=[]
for ref in refs:
 c=parts[ref];r.append({'ref':ref,'mpn':c['manufacturerId'],'supplier':c['supplierId'],'package':c['otherProperty'].get('Supplier Footprint'),'actual_land':c['footprint'],'scope':'OFFBOARD_PAUSED' if ref in ['SW1','SW2','SW3','SW4'] else 'MAINBOARD','disposition':'CUSTOM_FOOTPRINT_VENDOR_LIBRARY_DIFFERENCE; native warning retained, no waiver approved'})
for item in r:
 item['geometry_sha256']=hashlib.sha256(json.dumps(g.load_footprint(parts[item['ref']])['records'],sort_keys=True).encode()).hexdigest()
 item['approval_state']='NOT_APPROVED' if item['scope']=='MAINBOARD' else 'OUT_OF_SCOPE_PAUSED'
(P/'reports/r8-library-deviations.json').write_text(json.dumps({'native_warning_instances':13,'mainboard_instances':9,'offboard_instances':4,'rule_enabled':True,'items':r,'supplier_codes_retained':True,'approval_state':'HOLD_USER_REQUIRES_NATIVE_ZERO_WARNINGS','zero_native_warnings_required':True,'approved_by':None,'approval_date':None,'pcb_snapshot_sha256':hashlib.sha256((P/'snapshots/main-r7-r8b-final-reopened.json').read_bytes()).hexdigest(),'gerber_zip_sha256':hashlib.sha256((F/'PACK-V03-R7-R8-双层主板-候选Gerber.zip').read_bytes()).hexdigest(),'checkpoint_sha256':hashlib.sha256((P/'checkpoints/57-main-r7-procurement-r8-20261101.epro2').read_bytes()).hexdigest()},ensure_ascii=False,indent=2))
lines=['# R8 库匹配差异清单','', '原生检查仍有 13 项 ATTRMATCHCODE：主板 9 项，暂停的外部按键 4 项。下表记录原因与资料，不代表已获豁免或已实现零警告。规则、采购编号与实际自建封装均保留。','', '| 位号 | 采购型号 / LCSC | 实际封装 / UUID | 范围 | 批准状态 |','|---|---|---|---|---|']
for x in r:lines.append(f"| {x['ref']} | {x['mpn']} / {x['supplier']} | {x['actual_land']['name']} / `{x['actual_land']['uuid']}` | {x['scope']} | {x['approval_state']} |")
lines+=['','差异记录对应检查点 57 及 JSON 中锁定的封装 UUID/geometry_sha256；改库、改型号、改网表即须重审。用户决定：不接受豁免，保留原生零警告要求，暂缓发版。\n\n## 工程依据','', '- U4/U5/U6：采用原厂推荐焊盘修正版；最终实例 387 项尺寸检查见 main-r7-r8-extended-land-and-paste-audit.json；既有 J1/L1/U5/U3 检查见 main-r7-r8-land-pattern-audit.json。','- U8：保留 TI DRC0010J 修正后的端子、散热焊盘与分窗锡膏。系统库不同尺寸，不允许盲目替换。','- U10：保留 TI DBV6 推荐的 2.60 mm 焊盘中心跨距。已修正器件实体中错误的复位时间：CT 开路为 20 ms 典型，不是 20 µs。','- SW1–7：保留 ALPS 推荐的 1.8×1.1 mm 焊盘与禁布区；系统库的 1.2 mm 高焊盘不同。外部 SW1–4 不在主板投板包内。','- D1：原焊盘偏小；本轮改为 Littelfuse SMF 第 5 页推荐 1.3×1.4 mm、内间距 1.6 mm，两个底层 SMD，无钻孔。','', '4 项阻值单位警告（R15/R16/R19/R20）已经实际消除。C11/R17/R18/D1 的旧型号器件实体已修正；U10 的旧复位时间库属性也已修正。','', '不采用把自建封装改成系统库同名、清空供应商编号或关闭检查的办法。用户已保留原生零警告条件，此版本仍不满足；需逐项查明并修复实际匹配原因，原生复验清零后重新评估发板。']
(F/'库属性匹配差异清单.md').write_text('\n'.join(lines)+'\n')
for name in ['制板与装配说明.md','首板验收清单.md']:shutil.copy2(P/'manufacturing/20261101-main-r7-release'/name,F/name)
assembly_note=F/'制板与装配说明.md'
assembly_note.write_text(assembly_note.read_text().replace('当前原理图 R5、PCB R7。','当前原理图 R5、PCB R7，采用 R8 采购与封装修订；13 项库匹配警告尚未按零警告条件放行。')+'\nR8 装配补充：D1 实装 SMF6.0A-T13，阴极色带朝 VBUS_FUSED（pin1）；U10 CT 开路复位释放时间典型 20 ms，范围 12–28 ms。R15–R20 使用显式锡膏 FILL，实际 GTP/GBP 开口已核对，不能因自动外扩为负而删除这些图形。\n\nALPS SKQG 开关手工焊接按[原厂条件](https://tech.alpsalpine.com/e/products/detail/SKQGABE010/)控制：烙铁温度不超过 350℃、单次不超过 3 s、烙铁容量不超过 60 W；避免助焊剂从顶部渗入，不清洗开关，第二次焊接前恢复常温。实际工艺仍需试焊验证。\n')
test_note=F/'首板验收清单.md'
test_note.write_text(test_note.read_text().replace('裸板文件已经完成设计检查；','R8 候选文件的限定数字检查已完成，但未满足用户保留的原生零警告条件；').replace('不属于本次裸板放行','不属于裸板设计检查')+'\nR8 追加待测：D1 5.25 V 下漏电和极性；U10 CT 开路释放延时 12–28 ms；SW5–7 释放/按下状态及无常通。以上均未实测。\n')
test_note.write_text(test_note.read_text()+'\n'+(P/'reports/Fable51补充验收约束.md').read_text())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();snapshot=P/'snapshots/main-r7-r8b-final-reopened.json';checkpoint=P/'checkpoints/57-main-r7-procurement-r8-20261101.epro2'
readme='''# PACK V0.3 R7 主板 / R8 采购与封装修订候选包

**状态：候选，尚未按“原理图零警告”条件放行。** 原理图电气错误 0，但仍有 13 项自建封装与平台库匹配警告（主板 9 项、外部按键 4 项）；见[逐项差异清单](库属性匹配差异清单.md)。没有关闭规则或删除供应商编号。[Claude R8–R8d 复审](../../reports/claude-main-electrical-r8d-final-review.md)已完成，复审范围内电气、焊盘和 CAM 发现已关闭；用户已明确拒绝差异豁免，保留原生零警告要求并暂缓发版；[Fable 5.1 独立复审](../../reports/20261101-Fable51独立复审.md)已完成三轮独立审查与反馈复核；[实际处置与未关闭项](../../reports/20261101-Fable51反馈处置.md)保留可见，当前 13 项警告与实物测试未关闭。

主板原生 DRC 0；40 网络连通、16 关键连接通过；61 件采购元件的 SCH/PCB/器件实体 MPN 与供应商编号、BOM 导出已核对。4 组焊线焊盘 J5–J8 不作为采购件。按键板不在本包内。双层、24×94.5×1.2 mm、手工烙铁与热风装配基线保持。

本轮修复：R15/R16/R19/R20 的阻值单位；C11/R17/R18/D1 的旧器件实体；R18 75V 属性；U10 库中 CT 开路 20 ms 复位时间；D1 按 Littelfuse 原厂推荐增大焊盘。未移动器件或改变信号路由。

| 文件 | 用途 |
|---|---|
| [候选 Gerber ZIP](PACK-V03-R7-R8-双层主板-候选Gerber.zip) | 暂缓投板的冻结主板制造数据 |
| [采购 BOM](assembly/BOM-采购清单-UTF8.csv) | 32 组、61 件，按 Manufacturer Part / Supplier Part 采购 |
| [贴装坐标](assembly/CPL-mm-UTF8.csv) | 61 件，单位 mm，原生旋转约定 |
| [BOM/封装/料号对照](assembly/BOM-footprint-MPN-crosscheck.csv) | 每个位号的实际封装及器件实体 |
| [制板装配说明](制板与装配说明.md) | 板厂、双面装配及检查要求 |
| [首板测试](首板验收清单.md) | 尚未实测的上电/USB/电池/负载验收 |
| [Gerber 预览](Gerber-双面制造预览.png) | 制造数据渲染，非实物或原生截图 |
| [原生检查点 57](../../checkpoints/57-main-r7-procurement-r8-20261101.epro2) | 当前工程及可恢复库 |
| [Claude 逐项反馈处置](../../reports/20261101-Claude-R8反馈处置.md) | 原始审查、补证及纠正 |
| [93 帧阶段 GIF](../../demonstration/PCB-layout-progress-r17.gif) | 非连续录屏，包含真实失败与修复 |
| [SHA256](SHA256.json) | 文件校验值 |
| [暂缓发版状态](RELEASE-HOLD.json) | 用户零警告要求与未通过门槛，release_approved=false |

打开原生工程选择 `PACK_V03_MAIN_R7_HAND_SOLDER`，PCB UUID `fee77b071a08564b`。历史板与暂停的按键板仍在原生工程内，不得混用。旧检查点 55 与原打样包未覆盖。

`native-gerber/`、原生 BOM/CPL 保留原件。`cam-gerber/` 仅处理丝印，保持位号；铜/阻焊/锡膏/板框/钻孔未被 CAM 修改。ZIP 排除与完整 PTH 重复的 Via 钻孔文件，保留 IPC-D-356A 飞针网表。采购使用 BOM 的真实 MPN，不用 CPL 的描述性库标题。

未开展实焊、上电、负载、USB 或射频测试，不能用本次数字验收代替。

'''
readme+=f'最终 PCB 快照 SHA256：`{sha(snapshot)}`。原生检查点 SHA256：`{sha(checkpoint)}`。\n'
(F/'README.md').write_text(readme)
review={'native_pcb_drc':board['drc'],'schematic_drc':sch['pages'][0]['drc'],'critical_parts':[x for x in board['devices'] if x['component']['designator'] in ['C11','R15','R16','R17','R18','R19','R20','D1','U10']],'procurement_audit':'reports/r8-procurement-consistency.json','deviations':'reports/r8-library-deviations.json','checkpoint_sha256':sha(checkpoint),'snapshot_sha256':sha(snapshot)}
(P/'reports/r8-claude-review-bundle.json').write_text(json.dumps(review,ensure_ascii=False,indent=2))
print('R8 candidate README, deviation table and review bundle saved')

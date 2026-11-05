"""Read independent EDA exports; never modify EDA rules or waive errors."""
from pathlib import Path
import json,csv,collections,hashlib,zipfile,copy
R=Path(__file__).resolve().parents[1]
def read(name):return json.loads((R/'snapshots'/name).read_text())['result']
def validate(s,p):
 checks=[]
 def ck(name,ok,detail=''):checks.append({'检查':name,'结果':'PASS'if ok else'FAIL','依据或结果':detail})
 sch={c['props']['Designator']:c for c in s['netlist']['components'].values()}
 def n(ref,pin):return sch[ref]['pinInfoMap'][str(pin)]['net']
 maps={
 'USB-C双CC下拉':{'J1':{'A5':'USB_CC1','B5':'USB_CC2','A6':'USB_D_PLUS','B6':'USB_D_PLUS','A7':'USB_D_MINUS','B7':'USB_D_MINUS'},'R7':{'1':'USB_CC1','2':'GND'},'R8':{'1':'USB_CC2','2':'GND'}},
 '复位RC与麦克风下拉':{'R6':{'1':'3V3','2':'MCU_EN'},'C16':{'1':'MCU_EN','2':'GND'},'R3':{'1':'MIC_DOUT','2':'GND'}},
 'USB输入保护':{'F1':{'1':'USB_VBUS_RAW','2':'VBUS_FUSED'},'D1':{'1':'VBUS_FUSED','2':'GND'},'U5':{'A2':'VBUS_FUSED'}},
 'USB数据与ESD':{'U1':{'13':'USB_D_MINUS','14':'USB_D_PLUS'},'U9':{'1':'USB_D_PLUS','6':'USB_D_PLUS','3':'USB_D_MINUS','4':'USB_D_MINUS','2':'GND','5':'USB_VBUS_RAW'}},
 '电池与电源路径':{'J2':{'1':'VBAT','2':'GND','3':'BAT_NTC'},'U5':{'B2':'VSYS','C2':'VBAT','D2':'GND','D1':'BAT_NTC'}},
 '固定3V3升降压反馈':{'U8':{'1':'3V3','2':'BUCK_L2','3':'GND','4':'BUCK_L1','5':'VSYS','6':'VSYS','7':'GND','8':'BUCK_VINA','9':'GND','10':'3V3','11':'GND'},'L1':{'1':'BUCK_L1','2':'BUCK_L2'},'R9':{'1':'VSYS','2':'BUCK_VINA'},'C20':{'1':'BUCK_VINA','2':'GND'}},
 '电源旁路连接':{'C17':{'1':'VSYS','2':'GND'},'C18':{'1':'3V3','2':'GND'},'C19':{'1':'3V3','2':'GND'},'C7':{'1':'3V3','2':'GND'},'C8':{'1':'3V3','2':'GND'}},
 'IMU主I2C模式':{'U2':{'1':'GND','4':'IMU_INT','5':'3V3','6':'GND','7':'GND','8':'3V3','12':'3V3','13':'I2C_SCL','14':'I2C_SDA'}},
 '麦克风接口与声道':{'U3':{'1':'I2S_WS','2':'GND','3':'GND','4':'I2S_BCLK','5':'3V3','6':'MIC_DOUT'},'U1':{'4':'I2S_BCLK','5':'I2S_WS','6':'MIC_DOUT','7':'SPK_DIN'}},
 '功放供电与桥接输出':{'U4':{'1':'SPK_DIN','2':'PA_GAIN','4':'VSYS','7':'VSYS','8':'VSYS','9':'SPK_OUT_P','10':'SPK_OUT_N','14':'I2S_WS','16':'I2S_BCLK','17':'GND'},'R5':{'1':'VSYS','2':'PA_GAIN'},'J3':{'1':'SPK_OUT_P','2':'SPK_OUT_N'}},
 '马达供电与逻辑电平域':{'U6':{'1':'HAP_REG','2':'I2C_SCL','3':'I2C_SDA','4':'GND','5':'3V3','6':'3V3','7':'MOTOR_OUT_P','8':'GND','9':'MOTOR_OUT_N','10':'3V3'},'C12':{'1':'HAP_REG','2':'GND'},'J4':{'1':'MOTOR_OUT_P','2':'MOTOR_OUT_N'}},
 'I2C与充电中断':{'U1':{'12':'I2C_SDA','17':'I2C_SCL','18':'IMU_INT','19':'CHG_INT'},'U5':{'B1':'I2C_SCL','C1':'I2C_SDA','A1':'CHG_INT'}},
 '启动复位':{'U1':{'2':'3V3','3':'MCU_EN','27':'BOOT_N'},'R14':{'1':'3V3','2':'BOOT_N'},'SW6':{'1':'BOOT_N','2':'BOOT_N','3':'GND','4':'GND'},'SW7':{'1':'MCU_EN','2':'MCU_EN','3':'GND','4':'GND'}},
 '四个功能按键':{'U1':{'20':'KEY_LEFT','21':'KEY_RIGHT','22':'KEY_VOICE','23':'KEY_DRAW'}}}
 for idx,net in enumerate(['KEY_LEFT','KEY_RIGHT','KEY_VOICE','KEY_DRAW'],1):maps['四个功能按键']['SW'+str(idx)]={'1':net,'2':net,'3':'GND','4':'GND'}
 for name,rs in maps.items():
  wrong=[f'{ref}.{pin}: {n(ref,pin)} != {net}'for ref,ps in rs.items()for pin,net in ps.items()if n(ref,pin)!=net];ck(name,not wrong,'; '.join(wrong)or f'{sum(map(len,rs.values()))} 个引脚约束吻合；连接验证，不含实物性能')
 values={'R7':'5.1kΩ','R8':'5.1kΩ','R6':'10kΩ','C16':'1uF','R3':'100kΩ','R10':'10kΩ','R11':'10kΩ','R12':'10kΩ','R13':'10kΩ','R14':'10kΩ'}
 ck('关键电阻电容标称值',all(sch[r]['props'].get('Value')==v for r,v in values.items()),str(values))
 ck('原理图严格DRC',s['passed']is True and not s['drc'],'严格模式，无忽略项')
 ck('旧LDO已移除','U7'not in sch and sch['U8']['props']['Manufacturer Part']=='TPS63001DRCR')
 ck('未使用引脚显式标记',sum(x['noConnected']for d in s['devices']for x in d['pins'])==38,'38 个引脚；原因见审查记录')
 cs=[d['component']['designator']for d in p['devices']];ck('转板器件集合一致',len(cs)==len(set(cs))and set(cs)==set(sch),f'{len(cs)} 个器件')
 diffs=[];physical=0;logical=0
 for d in p['devices']:
  ref=d['component']['designator'];pads=collections.defaultdict(list)
  for x in d['pads']:pads[x['padNumber']].append(x);physical+=1
  for num,pi in sch[ref]['pinInfoMap'].items():
   logical+=1
   if num not in pads or any(x['net']!=pi['net']for x in pads[num]):diffs.append([ref,num])
  if set(pads)!=set(sch[ref]['pinInfoMap']):diffs.append([ref,'pin-set'])
 ck('所有焊盘与原理图网络一致',not diffs,f'{logical} 逻辑引脚 / {physical} 物理焊盘；差异 {diffs}')
 ck('每个器件有实际封装和焊盘',all(d['component'].get('footprint',{}).get('uuid')and d['pads']for d in p['devices']))
 return checks
s=read('06-reopened-schematic.json');p=read('pcb-imported.json');checks=validate(s,p)
# Deliberately swap one USB net to prove the validator rejects a real electrical error.
bad=copy.deepcopy(s)
for c in bad['netlist']['components'].values():
 if c['props']['Designator']=='U1':c['pinInfoMap']['13']['net']='USB_D_PLUS'
assert any(c['结果']=='FAIL'and c['检查']=='USB数据与ESD'for c in validate(bad,p))
# Deliberately corrupt a transferred pad to prove this is not a component-count-only check.
badp=copy.deepcopy(p);badp['devices'][0]['pads'][0]['net']='INTENTIONALLY_WRONG'
assert any(c['结果']=='FAIL'and c['检查']=='所有焊盘与原理图网络一致'for c in validate(s,badp))
assert all(c['结果']=='PASS'for c in checks),checks
with (R/'电气连接与转板验收.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.DictWriter(f,fieldnames=['检查','结果','依据或结果']);w.writeheader();w.writerows(checks)
with (R/'BOM-R2.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['位号','制造商','完整型号','商城料号','值','封装','备注'])
 for c in sorted(s['netlist']['components'].values(),key=lambda c:c['props']['Designator']):
  v=c['props'];w.writerow([v['Designator'],v.get('Manufacturer'),v.get('Manufacturer Part'),v.get('Supplier Part'),v.get('Value',''),v.get('Supplier Footprint',v.get('Footprint','')),'未自动核实实时库存/生命周期；按采购批次确认'])
res={'schematic_to_pcb_handoff':'PASS','product_layout_release':'PENDING','manufacturing_release':'NOT_READY','checks':checks,'negative_tests_passed':2,'pending':['冻结板框、孔位、连接器方向、叠层和天线净空','电池包/NTC、扬声器、马达具体规格与线束实物确认','实际PCB布局布线、未连接项清零、铜皮/间距/阻抗与DFM验证','充电/电源/音频/马达固件配置及样机工况测试'],'native_archive_integrity':zipfile.ZipFile(R/'AI控制器-R2-原理图与PCB起点.epro2').testzip()is None}
(R/'验收结果.json').write_text(json.dumps(res,ensure_ascii=False,indent=2));print('PASS',len(checks),'checks; 2 injected-fault tests; product release pending')

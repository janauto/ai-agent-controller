#!/usr/bin/env python3
"""Check explicitly defined draft nets; this is not product acceptance."""
import json,sys
from pathlib import Path
root=Path(__file__).parent
raw=json.loads(Path(sys.argv[1]).read_text() if len(sys.argv)>1 else (root/'原理图快照.json').read_text())
if raw.get('type')!='result': raise SystemExit('No valid EDA result')
components={c['ref']:c for c in raw['result']['components']}
expected={
'U1':{'1':'GND','2':'3V3','3':'MCU_EN','4':'I2S_BCLK','5':'I2S_WS','6':'MIC_DOUT','7':'SPK_DIN','12':'I2C_SDA','13':'USB_D_MINUS','14':'USB_D_PLUS','17':'I2C_SCL','18':'IMU_INT','19':'CHG_INT','40':'GND','41':'GND'},
'J1':{'1':'GND','2':'GND','3':'GND','4':'GND','A1-B12':'GND','B1-A12':'GND','A4-B9':'USB_VBUS_RAW','B4-A9':'USB_VBUS_RAW','A5':'USB_CC1','B5':'USB_CC2','A6':'USB_D_PLUS','B6':'USB_D_PLUS','A7':'USB_D_MINUS','B7':'USB_D_MINUS'},
'R7':{'1':'USB_CC1','2':'GND'},'R8':{'1':'USB_CC2','2':'GND'},
'U2':{'1':'GND','4':'IMU_INT','5':'3V3','6':'GND','7':'GND','8':'3V3','12':'3V3','13':'I2C_SCL','14':'I2C_SDA'},
'U3':{'1':'I2S_WS','2':'GND','3':'GND','4':'I2S_BCLK','5':'3V3','6':'MIC_DOUT'},
'J3':{'1':'SPK_OUT_P','2':'SPK_OUT_N'},'J4':{'1':'MOTOR_OUT_P','2':'MOTOR_OUT_N'},
'U4':{'9':'SPK_OUT_P','10':'SPK_OUT_N','1':'SPK_DIN','2':'PA_GAIN','3':'GND','4':'3V3','7':'3V3','8':'3V3','11':'GND','14':'I2S_WS','15':'GND','16':'I2S_BCLK','17':'GND'},
'U5':{'A2':'VBUS_FUSED','B2':'VSYS','C2':'VBAT','D2':'GND','D1':'BAT_NTC','B1':'I2C_SCL','C1':'I2C_SDA','A1':'CHG_INT'},
'U6':{'7':'MOTOR_OUT_P','9':'MOTOR_OUT_N','1':'HAP_REG','2':'I2C_SCL','3':'I2C_SDA','4':'GND','5':'3V3','6':'3V3','8':'GND','10':'3V3'},
'U7':{'1':'VSYS','2':'GND','3':'VSYS','5':'3V3'},
'C1':{'1':'3V3','2':'GND'},'C2':{'1':'3V3','2':'GND'},'R1':{'1':'3V3','2':'I2C_SDA'},'R2':{'1':'3V3','2':'I2C_SCL'},
'C3':{'1':'3V3','2':'GND'},'R3':{'1':'MIC_DOUT','2':'GND'},'C4':{'1':'VSYS','2':'GND'},'C5':{'1':'3V3','2':'GND'},'C6':{'1':'VSYS','2':'GND'},'C7':{'1':'3V3','2':'GND'},'C8':{'1':'3V3','2':'GND'},
'C9':{'1':'VBUS_FUSED','2':'GND'},'C10':{'1':'VSYS','2':'GND'},'C11':{'1':'VBAT','2':'GND'},'R4':{'1':'3V3','2':'CHG_INT'},'C12':{'1':'HAP_REG','2':'GND'},'C13':{'1':'3V3','2':'GND'},'C14':{'1':'3V3','2':'GND'},'C15':{'1':'3V3','2':'GND'},'R5':{'1':'3V3','2':'PA_GAIN'},'R6':{'1':'3V3','2':'MCU_EN'},'C16':{'1':'MCU_EN','2':'GND'}}
issues=[]; count=0
for ref,pins in expected.items():
 for pin,net in pins.items():
  count+=1;actual=components.get(ref,{}).get('pins',{}).get(pin,{}).get('net')
  if actual!=net: issues.append(f'{ref}.{pin}: expected {net}, actual {actual}')
print(f'Expected draft connections checked: {count}, mismatches: {len(issues)}')
for issue in issues:print(issue)
print(f"DRC passed: {raw['result']['passed']} (draft only; no hardware acceptance)")
sys.exit(bool(issues))

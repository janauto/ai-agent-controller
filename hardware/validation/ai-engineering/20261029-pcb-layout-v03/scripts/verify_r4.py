#!/usr/bin/env python3
"""Verify pin models, identity/net parity, and bounded topology checks.

This is not a simulator, SI/PI tool, complete ERC, or hardware acceptance.
Negative controls mutate in-memory copies only, never the EDA project.
"""
import collections,copy,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(name):return json.loads((ROOT/'snapshots'/name).read_text())['result']
def semantic(d):
    components={x['ref']:x for x in d['devices']}
    nets={v['props']['Designator']:v['pinInfoMap'] for v in d['netlist']['components'].values()}
    errors=[];outputs=collections.defaultdict(list)
    for ref,c in components.items():
        for pin in c['pins']:
            n=pin['pinNumber'];net=nets[ref][n]['net'];kind=pin['pinType']
            if kind=='Undefined':errors.append('undefined:'+ref+'.'+n)
            if pin['noConnected'] and net:errors.append('nc_connected:'+ref+'.'+n)
            if kind=='Ground' and net!='GND':errors.append('ground_wrong_net:'+ref+'.'+n)
            if kind=='OUT' and net:
                outputs[net].append(ref+'.'+n)
                if net=='GND':errors.append('output_to_ground:'+ref+'.'+n)
    for net,pins in outputs.items():
        if len(pins)>1:errors.append('multiple_push_pull_outputs:'+net)
    expected={'U1':{'1':'GND','2':'3V3','3':'MCU_EN','4':'I2S_BCLK','5':'I2S_WS','6':'MIC_DOUT','7':'SPK_DIN','12':'I2C_SDA','13':'USB_D_MINUS','14':'USB_D_PLUS','17':'I2C_SCL','18':'IMU_INT','19':'CHG_INT','20':'KEY_LEFT','21':'KEY_RIGHT','22':'KEY_VOICE','23':'KEY_DRAW','27':'BOOT_N','40':'GND','41':'GND'},
      'U2':{'1':'GND','4':'IMU_INT','5':'3V3','6':'GND','7':'GND','8':'3V3','12':'3V3','13':'I2C_SCL','14':'I2C_SDA'},
      'U5':{'A1':'CHG_INT','A2':'VBUS_FUSED','B1':'I2C_SCL','B2':'VSYS','C1':'I2C_SDA','C2':'VBAT','D1':'BAT_NTC','D2':'GND'},
      'U4':{'9':'SPK_P','10':'SPK_N'},'U6':{'2':'I2C_SCL','3':'I2C_SDA'},
      'R1':{'1':'3V3','2':'I2C_SDA'},'R2':{'1':'3V3','2':'I2C_SCL'},'C9':{'1':'VBUS_FUSED','2':'GND'}}
    # Net names for the bridge outputs are taken from the frozen R4 input.
    baseline=load('r4-before.json')['netlist']['components']
    base_by_ref={v['props']['Designator']:v['pinInfoMap'] for v in baseline.values()}
    for pin in ['9','10']:expected['U4'][pin]=base_by_ref['U4'][pin]['net']
    for ref,pins in expected.items():
        for number,net in pins.items():
            if nets[ref][number]['net']!=net:errors.append('interface:'+ref+'.'+number)
    for number in ['28','29','30']:
        pin=next(x for x in components['U1']['pins'] if x['pinNumber']==number)
        if nets['U1'][number]['net'] or not pin['noConnected']:errors.append('reserved_psram_pin:'+number)
    c9=components['C9']['component']
    if c9['supplierId']!='C90057' or c9['manufacturerId']!='GRM188R61E475KE11D':errors.append('C9_revision')
    return sorted(errors)
def setnet(d,ref,pin,net):
    for c in d['netlist']['components'].values():
        if c['props']['Designator']==ref:c['pinInfoMap'][pin]['net']=net
def main():
    before=load('r4-before.json');after=load('r4-erc-reopened-readback.json')
    a=before['netlist']['components'];b=after['netlist']['components'];assert set(a)==set(b)
    assert all(v['pinInfoMap']==b[k]['pinInfoMap'] for k,v in a.items())
    fields=['Manufacturer','Manufacturer Part','Supplier Part','Value','Footprint','Designator','Unique ID']
    assert all(all(v['props'].get(f)==b[k]['props'].get(f) for f in fields) for k,v in a.items())
    def pinstate(d):return sorted((x['ref'],p['pinNumber'],p['pinName'],p['x'],p['y'],p['noConnected']) for x in d['devices'] for p in x['pins'])
    assert pinstate(before)==pinstate(after)
    plans=json.loads((ROOT/'snapshots/erc-symbol-plan.json').read_text());models={r:p['types'] for p in plans for r in p['refs']}
    assert all(p['pinType']==models[d['ref']][p['pinNumber']] for d in after['devices'] for p in d['pins'])
    assert len(after['devices'])==56 and len(pinstate(after))==244
    assert after['drc']==[] and after['passed'] is True
    base_errors=semantic(after);assert not base_errors,base_errors
    trials=[]
    def trial(name,mutate,required):
        d=copy.deepcopy(after);mutate(d);errors=semantic(d);assert required in errors,(name,errors);trials.append({'name':name,'detected':errors})
    trial('I2S clock output short',lambda d:setnet(d,'U1','5','I2S_BCLK'),'multiple_push_pull_outputs:I2S_BCLK')
    trial('Charger input on ground',lambda d:setnet(d,'U5','A2','GND'),'interface:U5.A2')
    trial('Bridge output grounded',lambda d:setnet(d,'U4','10','GND'),'output_to_ground:U4.10')
    trial('Reserved octal PSRAM pin used',lambda d:setnet(d,'U1','28','TEST'),'reserved_psram_pin:28')
    trial('I2C pullup disconnected',lambda d:setnet(d,'R1','1',''),'interface:R1.1')
    trial('Wrong C9 material',lambda d:next(x['component'] for x in d['devices'] if x['ref']=='C9').update(supplierId='C5673'),'C9_revision')
    report={'scope':'Pin metadata, net/BOM parity, selected topology and offline negative controls only','full_electrical_validation':False,'physical_hardware_tested':False,'components':56,'pins':244,'types':dict(collections.Counter(p['pinType'] for d in after['devices'] for p in d['pins'])),'nc_count':sum(p['noConnected'] for d in after['devices'] for p in d['pins']),'pin_geometry_and_nc_unchanged':True,'pin_net_map_unchanged':True,'bom_unchanged_from_C9_updated_input':True,'eda_drc':after['drc'],'bounded_semantic_errors':base_errors,'negative_controls':trials,'reopened':True}
    (ROOT/'reports/R4电气类型与有限ERC复核.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='negative_controls'},ensure_ascii=False))
if __name__=='__main__':main()

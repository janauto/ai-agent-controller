#!/usr/bin/env python3
"""Prepare project-specific electrical models; preserve source pin geometry."""
import collections,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
PRIVATE='97be4eb72ce146b1b2c83b2b56b91851'
def main():
    baseline=json.loads((ROOT/'snapshots/r4-before.json').read_text())['result']
    docs=json.loads((ROOT/'snapshots/native-documents.json').read_text())
    groups=collections.defaultdict(list)
    for d in baseline['devices']:groups[d['component']['symbol']['uuid']].append(d)
    models={
      'U1':{**{str(i):'BI' for i in range(1,42)},**{str(i):'Ground' for i in [1,40,41]},'2':'Power','3':'IN',**{str(i):'OUT' for i in [4,5,7]},**{str(i):'IN' for i in [6,18,19,20,21,22,23,27]}},
      'U2':dict(zip(map(str,range(1,15)),['IN','BI','BI','OUT','Power','Ground','Ground','Power','BI','IN','OUT','IN','IN','BI'])),
      'U3':{'1':'IN','2':'IN','3':'Ground','4':'IN','5':'Power','6':'OUT'},
      'U4':dict(zip(map(str,range(1,18)),['IN','IN','Ground','IN','Passive','Passive','Power','Power','OUT','OUT','Ground','Passive','Passive','IN','Ground','IN','Ground'])),
      'U5':{'A1':'Open Collector','A2':'Power','B1':'BI','B2':'Power','C1':'BI','C2':'Power','D1':'BI','D2':'Ground'},
      'U6':dict(zip(map(str,range(1,11)),['OUT','IN','BI','IN','IN','Power','OUT','Ground','OUT','Power'])),
      'U8':dict(zip(map(str,range(1,12)),['Power','IN','Ground','IN','Power','IN','IN','Power','Ground','IN','Ground'])),
      'U9':dict(zip(map(str,range(1,7)),['Passive','Ground','Passive','Passive','Power','Passive']))}
    plans=[]
    for index,(symbol,devices) in enumerate(groups.items()):
        ref=devices[0]['ref'];records=docs[symbol]['records'];meta=next(b for h,b in records if h['type']=='META')
        original,library=meta['source'].split('|');pinrows={h['id']:b for h,b in records if h['type']=='PIN'}
        attrs=collections.defaultdict(dict)
        for h,b in records:
            if h['type']=='ATTR' and b.get('parentId') in pinrows:attrs[b['parentId']][b['key']]=b['value']
        numbers={v['Pin Number'] for v in attrs.values()}
        types=models[ref] if ref in models else {n:'Passive' for n in numbers}
        assert set(types)==numbers,(ref,numbers,types)
        plan={'index':index,'ref':ref,'refs':[d['ref'] for d in devices],'symbol':symbol,'source_uuid':original,'source_library':library,'private_library':PRIVATE,'types':types,'expected_pins':pinrows,'expected_pin_attributes':dict(attrs),'components':{d['id']:d['ref'] for d in devices}}
        if ref=='C1':plan.update(private_uuid='b8102689d17c4fb9b4f6a960d384fba3',cached_uuid='8ccad080a9cefc49')
        else:
            title='PACK_V03_ERC_'+ref
            script=f"const uuid=await eda.lib_Symbol.copy({json.dumps(original)},{json.dumps(library)},{json.dumps(PRIVATE)},undefined,{json.dumps(title)});if(!uuid)throw Error('Symbol copy failed');return {{uuid,ref:{json.dumps(ref)}}};\n"
            (ROOT/'scripts'/f'erc-copy-{index:02d}-{ref}.js').write_text(script)
        plans.append(plan)
    (ROOT/'snapshots/erc-symbol-plan.json').write_text(json.dumps(plans,ensure_ascii=False,indent=2))
    print('Prepared',len(plans),'models,',sum(len(x['refs']) for x in plans),'components')
if __name__=='__main__':main()

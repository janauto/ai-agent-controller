# coding: utf-8
from pathlib import Path
import json, collections, hashlib
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font, PatternFill,Alignment
from openpyxl.utils import get_column_letter
R=Path(__file__).resolve().parent;S=R.parent
old=json.loads((S/'报价原表解析.json').read_text())['sheet'][6:]
sn=json.loads((R/'final-sch-net.json').read_text())['components'];pn=json.loads((R/'final-pcb-net.json').read_text())['components']
checks=[]
for uid,c in pn.items():
 a=sn[uid];refs=c['props']['Designator']
 for key in ['Device','Manufacturer Part','Manufacturer','Supplier Part','Designator']:assert a['props'].get(key)==c['props'].get(key),(refs,key)
 np=lambda d:{k:v['net']for k,v in d['pinInfoMap'].items()};assert np(a)==np(c),(refs,'nets')
 checks.append(refs)
assert len(checks)==65
oldbyref={ref:r for r in old for ref in r[7].split(',')};assert len(oldbyref)==61
current={c['props']['Designator']:c for c in pn.values()};groups=collections.OrderedDict()
for ref in oldbyref:
 p=current[ref]['props'];code=p['Supplier Part'];g=groups.setdefault(code,{'p':p,'refs':[]});g['refs'].append(ref)
assert len(groups)==32
stock={
'C136423':dict(moq=5,unit=.9484,stock=18610,url='https://item.szlcsc.com/147739.html',note='MC-311D；固定脚与1.2mm板厚需样板检查；未付款锁货'),
'C705957':dict(moq=50,unit=.0978,stock=4150,url='https://item.szlcsc.com/742477.html',note='221k 0.5%；精度如实更新，弱USB供电边界见报告'),
'C914434':dict(moq=10,unit=.4146,stock=2260,url='https://item.szlcsc.com/985114.html',note='MCC 6V单向TVS；保留原铜盘，真实原生实例'),
'C5656610':dict(moq=1,unit=28.13,stock=2381,url='https://item.szlcsc.com/6577565.html',note='ICS-43434；声孔改0.5mm；本次满足页面快发，成本上升')}
def style(ws,widths):
 ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
 for row in ws:
  for c in row:c.font=Font(name='Arial',size=10);c.alignment=Alignment(vertical='top',wrap_text=True)
  ws.row_dimensions[row[0].row].height=38
 for c in ws[1]:c.font=Font(name='Arial',size=10,bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='174A5B')
 for i,w in enumerate(widths,1):ws.column_dimensions[get_column_letter(i)].width=w
 ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.page_setup.orientation='landscape';ws.page_setup.paperSize=ws.PAPERSIZE_A3;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.print_title_rows='1:1'
wb=Workbook();ws=wb.active;ws.title='当前BOM-32项'
ws.append(['Manufacturer Part','Manufacturer','Footprint','Supplier Part','Designator','Quantity','Value','原生封装UUID','状态'])
for code,g in groups.items():
 p=g['p'];ws.append([p['Manufacturer Part'],p['Manufacturer'],p['FootprintName'],code,','.join(g['refs']),len(g['refs']),p.get('Value',''),p['Footprint'],'HOLD；J2快发替代未闭环'if code=='C160403'else '当前原生版本；整板HOLD'])
style(ws,[34,26,42,16,38,10,22,38,42])
q=wb.create_sheet('采购金额估算');q.append(['商城编号','位号','型号','装板用量','最低购买量','含税单价元','最低购买小计元','单板用量成本元','本次库存','交期依据','来源时间','链接','说明'])
for i,(code,g) in enumerate(groups.items(),2):
 p=g['p'];oldr=oldbyref[g['refs'][0]];v=stock.get(code)
 if v:qty=max(len(g['refs']),v['moq']);unit=v['unit'];st=v['stock'];delivery='页面现货最快4小时发货';date='2026-11-04 本轮页面';url=v['url'];note=v['note']
 else:qty=max(len(g['refs']),int(oldr[21]));unit=float(oldr[25]);st=int(oldr[23]);delivery=oldr[20];date='2026-11-04 01:25原报价，未全部刷新';url=oldr[18];note='保留原报价；按MOQ合并重复料，需商城重新配单'
 if code=='C160403':st=0;delivery='国内无现货；原报价合作库存约3工作日';note='4小时目标未闭环；候选C5151176未获兼容批准，未代入'
 q.append([code,','.join(g['refs']),p['Manufacturer Part'],len(g['refs']),qty,unit,f'=ROUND(E{i}*F{i},2)',f'=D{i}*F{i}',st,delivery,date,url,note])
 for col in [6,7,8]:q.cell(i,col).number_format='0.0000'if col!=7 else '0.00'
q.append(['合计','','','=SUM(D2:D33)','','','=SUM(G2:G33)','=SUM(H2:H33)'])
style(q,[16,38,34,12,14,16,20,20,14,35,37,45,65])
x=wb.create_sheet('前后对比');x.append(['项目','原始报价/原值','本版/候选','结论'])
for row in [
['原报价34行显示小计',sum(float(r[27])for r in old),'','原表头207.13与行和207.09相差0.04，保留原差异'],
['原型号合并32项',200.79,'','只合并C1591、C25803重复MOQ，可省6.30'],
['本版最低购买估算','','=\'采购金额估算\'!G34','未叠加会员券、运费；部分原报价与本轮价格混合，不是商城新报价单'],
['麦克风U3',8.50,28.13,'C19190864→C5656610，快发替代更贵19.63元'],
['USB J1采购包',5.60,4.74,'C5184243→C136423，按5个MOQ'],
['R17采购包',.91,4.89,'C705748→C705957，按50个MOQ；单价下降但采购包更贵'],
['D1采购包',.24,4.15,'C1977303→C914434，按10个MOQ；包成本上升'],
['J2 C160403',8.03,'候选C5151176 5个2.64元','有435库存/最快4小时，但实际配对与焊盘定位未闭环，未采用'],
['L1 C122469',25.19,'C6012410同厂升级37.26元','旧料一件价格；升级料更贵，不作为降本替换'],
['C15849','早期看到库存后变化','本轮国内0库存，未采用','保留C5673，旧评估文件不是当前采购指令'],
['设计边界','双层','双层；65元件269焊盘','元件位置未变，声孔0.4→0.5mm，局部9段GND/CHG_INT修线，另3段BCLK已受控恢复R3并保存重开验证'],
['验收','原生DRC0','保存重开SCH2页及PCB完整DRC0','不等于整板音频/USB/声学/焊接实测通过；保持HOLD'],
['发货条件','4小时内发货目标','页面最快4小时','非今天实际发货承诺，需下单时按数量/仓库/截单时点确认']]:x.append(row)
style(x,[30,30,50,105])
x=wb.create_sheet('待核候选');x.append(['位号','候选编码','型号','现货','MOQ','单价元','链接','未采用原因'])
x.append(['J2','C5151176','CNJMA1001WR-S-3P',435,5,.5286,'https://item.szlcsc.com/5776575.html','推荐信号盘/固定盘/行距不同；实际电池插壳跨品牌配对未确认，不能直接换'])
style(x,[12,18,35,12,12,15,50,110]);wb.save(R/'E24-R4-当前BOM与采购估算-HOLD.xlsx')
# BOM-only upload file uses the same verified current component grouping.
b=Workbook();w=b.active;w.title='BOM'
for row in ws.iter_rows(values_only=True):w.append(list(row[:7]))
style(w,[34,26,42,16,38,12,24]);b.save(R/'E24-R4-重新询价BOM-合并32项.xlsx')
report={'schematic_pcb_components_matching':65,'pin_networks_matching':True,'bom_refs':61,'bom_lines':32,'excluded_no_purchase':['J5','J6','J7','J8'],'changed_codes':stock,'pending':['J2 C160403 4-hour drop-in not approved'],'release_authorized':False}
(R/'BOM一致性验证.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))

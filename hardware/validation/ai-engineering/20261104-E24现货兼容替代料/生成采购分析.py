# coding: utf-8
"""Build quote analysis and an unchanged-MPN merged re-quotation BOM."""
from pathlib import Path
import json
from collections import OrderedDict
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

base = Path(__file__).resolve().parent
rows = json.loads((base / '报价原表解析.json').read_text())['sheet'][6:]
groups = OrderedDict()
for r in rows:
    key = (r[0], r[1], r[2], r[17])
    g = groups.setdefault(key, {'row': r, 'refs': [], 'qty': 0, 'purchase': 0})
    g['refs'] += r[7].split(',')
    g['qty'] += int(r[8])
    g['purchase'] += int(r[24])
assert len(groups) == 32
assert len({d for g in groups.values() for d in g['refs']}) == 61

def style(ws, widths):
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for row in ws:
        for cell in row:
            cell.font = Font(name='Arial', size=10)
            cell.alignment = Alignment(vertical='top', wrap_text=True)
        ws.row_dimensions[row[0].row].height = 34
    for c in ws[1]:
        c.font = Font(name='Arial', size=10, bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='174A5B')
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A3
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = '1:1'

wb = Workbook(); ws = wb.active; ws.title = '原型号合并BOM'
ws.append(['Manufacturer Part','Manufacturer','Footprint','Supplier Part','Designator','Quantity','Value'])
for key,g in groups.items():
    r=g['row']; ws.append([r[0],r[1],r[2],r[17],','.join(g['refs']),g['qty'],r[6]])
style(ws,[32,26,45,18,40,14,25])
info=wb.create_sheet('说明');info.append(['项目','说明'])
for v in [
('用途','一套样板重新询价；仅合并重复相同料号，未应用任何替代。'),
('基准','用户上传 BOM261104000296，2026-11-04 01:25:25。'),
('数量','Quantity 是实际装板需求，商城将按 MOQ 调整采购；不是订单数量。'),
('边界','非发板放行单，未改变 PCB/原理图/规则，未提交订单。'),
('来源','输入来源.json 保存原 XLS 路径及 SHA256；原表数值以原文件为准。')]:info.append(v)
style(info,[20,110]);wb.save(base/'重新询价BOM-原型号合并32项.xlsx')

wb=Workbook();ws=wb.active;ws.title='原报价分析'
ws.append(['位号','型号','商城编号','封装','实际用量','原购买量','报价单价元','原显示小计元','实际用量成本元','渠道','交期','库存','来源'])
for i,r in enumerate(rows,2):
    ws.append([r[7],r[0],r[17],r[2],int(r[8]),int(r[24]),float(r[25]),float(r[27]),f'=E{i}*G{i}',r[19],r[20],int(r[23]),r[18]])
    ws.cell(i,7).comment=Comment('来源：用户 XLS，2026-11-04 01:25:25；不是全部实时重报价。','Codex')
    for col in [7,8,9]:ws.cell(i,col).number_format='0.0000'
ws.append(['合计','','','','','','=SUM(H2:H35)','','=SUM(I2:I35)'])
# Place the original row-total aggregation in its own amount column.
ws['G36']=None;ws['H36']='=SUM(H2:H35)'
style(ws,[32,32,17,36,12,12,14,16,18,23,23,15,45])

ws=wb.create_sheet('合并采购计算')
ws.append(['商城编号','型号','合并位号','装板数量','原购买总量','合并采购量假设','原单价元','原采购计算元','合并计算元','差额元','来源与假设'])
for i,(key,g) in enumerate(groups.items(),2):
    r=g['row']; qty=max(int(r[21]),g['qty'])
    ws.append([r[17],r[0],','.join(g['refs']),g['qty'],g['purchase'],qty,float(r[25]),f'=E{i}*G{i}',f'=F{i}*G{i}',f'=H{i}-I{i}','仅按原 MOQ 和单价估算；折扣、增量与实时库存须重新配单'])
    for j in [7,8,9,10]:ws.cell(i,j).number_format='0.0000'
ws.append(['合计','','','','','','','=SUM(H2:H33)','=SUM(I2:I33)','=SUM(J2:J33)'])
style(ws,[17,32,38,12,15,18,15,18,18,15,55])

ws=wb.create_sheet('现货替代候选')
ws.append(['位号','原型号','候选/商城编号','页面MOQ','对应单价元','本次库存','交期说明','兼容与决定','来源'])
candidates=[
['C12,C13,C16','CL10A105KA8NNNC / C5673','CL10A105KB8NNNC / C15849',50,.0884,584450,'最快4小时发货','优先建议；0603、1uF、±10%、X5R、50V；待有效电容/应用核对及原生属性复验，未替换','https://item.szlcsc.com/16531.html'],
['L1','XFL4020-222MEC / C122469','XGL4020-222MEC / C6012410',1,37.26,3953,'最快4小时发货','厂家兼容系列；一件比原件贵，不推荐本次降本','https://item.szlcsc.com/6950807.html'],
['L1','XFL4020-222MEC / C122469','SRP4020FA-2R2M / C2047420',1,13.15,91,'最快4小时发货','只列候选；焊盘、外形公差及机械净空未通过，不可直接代入','https://item.szlcsc.com/2138987.html'],
['U3','SPH0645LM4H-B-8 / C19190864','SPH0645LM4H-B / C45337831',1,12.53,0,'需订货','不满足现货和降本要求','https://item.szlcsc.com/47424416.html'],
['J1','USB4105-GF-A-120 / C5184243','原型号另一供货档',800,3.8646,1600,'订货3–5工作日','库存属于该供货档，800个起购；不适合一套，不能视为一件现货','https://item.szlcsc.com/5849584.html'],
['R17','RT0603BRD07221KL / C705748','保持原型号；暂未找到合格现货',None,None,0,'国内0；海外代购当前8–14工作日','不可降为220k或1%；候选国际/国产多为0库存','https://item.szlcsc.com/742268.html'],
['D1','SMF6.0A-T13 / C1977303','保持原型号；其他品牌待核对',1,.2394,0,'需订货','无货；同名TVS不能未经浪涌/漏电/尺寸核对直接替换','https://item.szlcsc.com/2068841.html']]
for r in candidates:ws.append(r)
style(ws,[20,34,40,14,17,15,25,65,45])
ws=wb.create_sheet('结论与来源');ws.append(['项目','数值或结论','证据/限制'])
for r in [
['报价表头优惠后元',203.30,'用户原 XLS；不含待确认和无法匹配项'],
['报价表头原价元',207.13,'用户原 XLS'],
['行小计合计元',"='原报价分析'!H36",'原34行显示数值之和，和表头差0.04，保留差异'],
['实际单板物料成本元',"='原报价分析'!I36",'实际用量乘报价单价；不是可支付金额，不含PCB/焊接/运费'],
['重复合并节省元',"='合并采购计算'!J34",'按原单位价格，未重算优惠'],
['电容原包显示金额元',8.84,'原报价50个'],
['电容候选包金额元',"='现货替代候选'!D2*'现货替代候选'!E2",'本次国内页50个起购'],
['电容包差额元','=B7-B8','该替代尚未写入，最终需应用核对'],
['合并加电容潜在节省元','=B6+B9','不是新报价总价或每块板节省'],
['当前版本状态','HOLD','没有改料；WS回流与最终Fable验收仍待闭环'],
['时效','2026-11-04','页面查询瞬时库存；最快发货不等于送达，未锁库存'],
['厂家电容依据','0603 1uF X5R ±10% 50V，0.8±0.1mm厚','https://product.samsungsem.com/mlcc/CL10A105KB8NNN.do'],
['候选电感依据','Bourns关键电气值相近但实际焊盘兼容未完成','https://www.bourns.com/docs/product-datasheets/srp4020fa.pdf'],
['失败证据','搜索接口不相关、详情接口403、页面早读尚未完成加载','原始尝试在查询原始数据/；页面复读后才采用价格库存']]:ws.append(r)
style(ws,[30,65,90])
wb.save(base/'采购成本与现货替代评估.xlsx')
print(json.dumps({'rows':len(rows),'merged':len(groups),'designators':61,'workbooks':[p.name for p in base.glob('*.xlsx')]},ensure_ascii=False))

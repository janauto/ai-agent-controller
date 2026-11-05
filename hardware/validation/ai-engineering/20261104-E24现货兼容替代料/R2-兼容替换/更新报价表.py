from pathlib import Path
from collections import OrderedDict
import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

base = Path(__file__).resolve().parent
rows = json.loads((base.parent / '报价原表解析.json').read_text())['sheet'][6:]
groups = OrderedDict()
for r in rows:
    key = (r[0], r[1], r[2], r[17])
    g = groups.setdefault(key, {'row': r, 'refs': [], 'qty': 0, 'buy': 0, 'amount': 0})
    g['refs'].extend(r[7].split(','))
    g['qty'] += int(r[8]); g['buy'] += int(r[24]); g['amount'] += float(r[27])
assert len(groups) == 32
refs = [n for g in groups.values() for n in g['refs']]
assert len(refs) == len(set(refs)) == 61

def style(w):
    w.freeze_panes = 'A2'
    w.auto_filter.ref = w.dimensions
    for row in w:
        for cell in row:
            cell.font = Font(name='Arial', size=10)
            cell.alignment = Alignment(wrap_text=True, vertical='top')
        w.row_dimensions[row[0].row].height = 48
    for c in w[1]:
        c.font = Font(name='Arial', size=10, bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='174A5B')
    for col in range(1, w.max_column + 1):
        w.column_dimensions[get_column_letter(col)].width = 26
    w.sheet_properties.pageSetUpPr.fitToPage = True
    w.page_setup.orientation = 'landscape'
    w.page_setup.paperSize = w.PAPERSIZE_A3
    w.page_setup.fitToWidth = 1
    w.page_setup.fitToHeight = 0

wb = Workbook(); w = wb.active; w.title = '当前原生BOM合并32项'
w.append(['Manufacturer Part','Manufacturer','Footprint','Supplier Part','Designator','Quantity','Value'])
for g in groups.values():
    r=g['row'];w.append([r[0],r[1],r[2],r[17],','.join(g['refs']),g['qty'],r[6]])
w=wb.create_sheet('候选变更未写入')
w.append(['位号','原采购料号','候选采购料号','候选型号','核验状态','原生状态'])
w.append(['C12,C13,C16','C5673','C15849','CL10A105KB8NNNC','尺寸/标称电气/偏压比较通过；最新现货0，待供货核实','接口中断，未写入；禁止当作正式变更'])
w.append(['R17','C705748','C705957','RT0603DRD07221KL','0.5%功能预算通过，须独立复审；50个起购','未写入；不得标成0.1%'])
w.append(['J1','C5184243','C52766457','MLD-TYPE-C-3.1-16PIN-L7.35','XY主要尺寸接近；固定脚长度、机械与手焊待核验','未写入，未批准替换'])
w=wb.create_sheet('说明');w.append(['项目','说明'])
for item in [
    ('状态','HOLD；当前BOM只合并重复采购号，没有改料。候选页不可当作已应用原生BOM。'),
    ('输入','BOM261104000296；原始XLS SHA及路径见上级输入来源.json。'),
    ('原生核对','61个位号的MPN与E24快照全部一致；另外J5/J6/J7/J8未列于本次采购报价。'),
    ('数量','Quantity为一块板实际用量，商城仍按MOQ/增量调整；没有下单。'),
    ('验证','原生修改前PCB DRC为0，原生改料未发生，不能据此宣称改料后或整机验收通过。'),
    ('报告','核对结论.md，含库存变化、计算依据、失败、恢复入口与待办。')]:w.append(item)
for w in wb:style(w)
wb.save(base/'当前BOM与候选替换-R2.xlsx')

wb=Workbook();w=wb.active;w.title='采购合并测算'
w.append(['采购号','位号','用量','原购买总量','合并后购买量','原报价单价元','原显示金额元','合并显示金额测算元','差额元','来源与限制'])
for i,g in enumerate(groups.values(),2):
    r=g['row']; buy=max(int(r[21]),g['qty'])
    w.append([r[17],','.join(g['refs']),g['qty'],g['buy'],buy,float(r[25]),g['amount'],f'=IF(D{i}=E{i},G{i},ROUND(E{i}*F{i},2))',f'=G{i}-H{i}','2026-11-04原报价；只重算重复项，其他金额保留；不是商城新报价'])
w.append(['合计','','','','','','=SUM(G2:G33)','=SUM(H2:H33)','=SUM(I2:I33)'])
w=wb.create_sheet('现货与候选价格')
w.append(['位号','型号','采购号','MOQ','对应单价元','起订金额元','库存','交期','结论','来源'])
records=[
 ['C12,C13,C16','CL10A105KB8NNNC','C15849',50,.0884,0,'未确认；现货0但同时显示最快4小时','兼容核验通过；供货待核实，未写入','https://item.szlcsc.com/16531.html'],
 ['R17','RT0603DRD07221KL','C705957',50,.0978,4150,'最快4小时发货','0.5%候选；功能预算通过，待原生复验','https://item.szlcsc.com/742477.html'],
 ['J1','MLD-TYPE-C-3.1-16PIN-L7.35','C52766457',10,.3501,2820,'最快4小时发货','固定脚/手焊待核验，未批准','https://item.szlcsc.com/55672784.html'],
 ['U3','SPH0645LM4H-1-8','C19272537',10,43.7089,1019,'订货1–3工作日','价格及MOQ不合本次目标；兼容未完成','https://item.szlcsc.com/20550819.html'],
 ['U3','SPH0655LM4H-1-8','见来源',1,4.64,2861,'最快4小时发货','排除：PDM，不是当前I²S接口','https://item.szlcsc.com/23892901.html'],
 ['D1','SMF6.0A HXY','C7466388',50,.1034,0,'需订货','参数接近但无货；未批准','https://item.szlcsc.com/8509932.html']]
for i,r in enumerate(records,2):w.append(r[:5]+[f'=D{i}*E{i}']+r[5:])
w=wb.create_sheet('R17功能预算')
w.append(['参数','原0.1%','候选0.5%','来源/假设'])
data=[['R17标称Ω',221000,221000,'原生网络'],['R18标称Ω',24300,24300,'原生网络'],['R17精度',.001,.005,'Yageo RT系列'],['R18精度',.001,.001,'原料不变'],['TCR每°C',25e-6,25e-6,'同系列25ppm'],['温差°C',100,100,'相对25°C到125°C保守上界'],['VIT标称V',.405,.405,'TI TPS3808 Rev N'],['VIT误差',.02,.02,'G01最大误差'],['迟滞上限',.03,.03,'G01最大迟滞'],['SENSE漏电A',25e-9,25e-9,'TI最大绝对值'],['R17上界Ω','=B2*(1+B4+B6*B7)','=C2*(1+C4+C6*C7)','精度和温漂线性叠加'],['R17下界Ω','=B2*(1-B4-B6*B7)','=C2*(1-C4-C6*C7)','同上'],['R18上界Ω','=B3*(1+B5+B6*B7)','=C3*(1+C5+C6*C7)','同上'],['R18下界Ω','=B3*(1-B5-B6*B7)','=C3*(1-C5-C6*C7)','同上'],['下降阈值下界V','=B8*(1-B9)*(1+B13/B14)-B11*B12','=C8*(1-C9)*(1+C13/C14)-C11*C12','包含漏电保守项'],['上升阈值上界V','=B8*(1+B9)*(1+B10)*(1+B12/B15)+B11*B12','=C8*(1+C9)*(1+C10)*(1+C12/C15)+C11*C12','包含迟滞及漏电'],['既有弱电源边界V',4.4,4.4,'沿用项目原有阈值预算，不改验收边界'],['边界余量V','=B18-B17','=C18-C17','正数为预算通过，不能代替实测']]
for r in data:w.append(r)
w=wb.create_sheet('结论');w.append(['项目','金额/状态','限制'])
for r in [
 ['原34行显示总额',"='采购合并测算'!G34",'与原报价表头207.13差0.04，保留原差异'],
 ['仅合并后测算',"='采购合并测算'!H34",'32行；未重算优惠、运费或实时变价'],
 ['合并节省测算',"='采购合并测算'!I34",'C1591与C25803重复购买合并'],
 ['C15849潜在包差额','=8.84-\'现货与候选价格\'!F2','候选无已确认现货；未计入已落实节省'],
 ['R17候选整包成本',"='现货与候选价格'!F3",'50个起订，不能只乘一块板用量'],
 ['R17相对原一件显示金额增量','=B6-0.91','为缩短交期，样板采购额增加'],
 ['原报价优惠后金额',203.30,'仅记录用户原单；未获得新的商城优惠报价'],
 ['本次新商城报价','未生成','仅更新测算；未上传、未创建订单、未锁库存'],
 ['原生状态','未替换 / HOLD','接口不可响应；方案及恢复点已归档']]:w.append(r)
for w in wb:style(w)
wb.save(base/'报价与现货测算-R2-非商城报价.xlsx')
print(json.dumps({'merged_rows':32,'unique_refs':61,'outputs':[p.name for p in base.glob('*.xlsx')]},ensure_ascii=False))

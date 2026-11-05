from pathlib import Path
import json,sys,ast
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Patch
from shapely.geometry import Point,box,LineString,Polygon
from shapely.affinity import rotate,translate,scale
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';C=Path('/tmp/pack-v03-e20-cache');sys.path.insert(0,str(P/'scripts'));import check_geometry as g
for node in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(node,ast.FunctionDef)and node.name in['padshape','pathshape']:exec(compile(ast.Module(body=[node],type_ignores=[]),'<shape>','exec'))
r=json.loads((C/'E20C-marker-reopened-final.json').read_text())['result'];cs={c['designator']:c for c in r['components']};docs=json.loads((C/'E20C-clean-embedded-library.json').read_text());refs=['U4','U5','U6','U8','U10','D1','J1','J2','J3','J4','U2','U3'];fig,axs=plt.subplots(3,4,figsize=(16,12));rows=[]
for ax,ref in zip(axs.flat,refs):
 c=cs[ref];pads=[b for h,b in docs[c['footprint']['uuid']]if h['type']=='PAD'];shapes=[]
 for b in pads:
  q=g.transform(padshape(b),c);shapes.append(q);x,y=q.centroid.coords[0];ax.add_patch(Patch(list(q.exterior.coords),facecolor='#e5b94e',edgecolor='#785818',linewidth=.5));ax.text(x,y,b['num'],ha='center',va='center',fontsize=8 if ref!='J1'else 7,rotation=90 if ref=='J1' and len(b['num'])>3 else 0)
 bounds=[q.bounds for q in shapes];lo=[min(x[0]for x in bounds),min(x[1]for x in bounds)];hi=[max(x[2]for x in bounds),max(x[3]for x in bounds)];ax.set_xlim(lo[0]-.5,hi[0]+.5);ax.set_ylim(lo[1]-.5,hi[1]+.5)
 if c['layer']==2:ax.invert_xaxis()
 ax.set_aspect('equal');ax.grid(alpha=.1);ax.set_title(ref+' / '+('TOP'if c['layer']==1 else'BOTTOM - viewed from component side'));ax.set_xlabel('Board X / mm');ax.set_ylabel('Board Y / mm')
 if ref=='D1':ax.text(.02,.02,'Pin 1 = K / VBUS_FUSED\nPin 2 = A / GND',transform=ax.transAxes,fontsize=9,bbox={'facecolor':'white','alpha':.8,'edgecolor':'none'})
fig.suptitle('E20C manual assembly - actual footprint pad numbering\nBottom parts are mirrored to the component-side view; numbers are drawing annotations, not added PCB copper',fontsize=14);fig.tight_layout(rect=(0,0,1,.94));fig.savefig(D/'E20C-assembly-pad-numbering.png',dpi=180);plt.close(fig)
text='''# E20C 手工装配与首次通电入口

本文件是装配指导，不是实体焊接/通电通过报告。图中编号从最终原生封装读取；底层器件已按从元件面观察镜像显示，不能直接拿同XY投影图判断底面左右。

![关键器件焊盘编号](E20C-assembly-pad-numbering.png)

## 采购与方向

- 主板65个实体，采购61颗，BOM32行。J5–J8是手焊线铜焊盘，不采购连接器；外置SW1–SW4/J9–J12不在主板装配范围。
- D1是单向SMF6.0A-T13：1脚阴极K接VBUS_FUSED，2脚阳极A接GND。新增丝印竖条标记阴极侧；对照器件本体阴极色带。
- L1购买 **XFL4020-222MEC / 2.2µH**，不要按历史封装名称XAL4030-332MEC误买3.3µH。该名称用于沿用相容焊盘几何，真实采购料号以BOM为准。
- U4/U8裸露中心焊盘和U5球栅不能靠外侧烙铁拖焊完成。采用锡膏、热风/预热工艺；先焊这些低矮器件，再装高连接器和模块，保留返修空间。焊接温度曲线遵循采购器件资料与实际设备，不虚构统一热风温度。
- U5焊点在器件下方，外观检查不能证明全部球焊接通过；样板需实际连通/功能验证，条件允许时用X-ray检查。

## 接口焊盘与网络

下表编号均为封装焊盘编号，不推定电池、扬声器或马达线材颜色。GND/NTC/电源必须按实物端子逐一确认。

|接口|面|焊盘|网络|板坐标X/Y mm|
|---|---|---|---|---|
'''
for ref in ['J1','J2','J3','J4','J5','J6','J7','J8']:
 c=cs[ref]
 for p in r['pins'][c['primitiveId']]:text+=f"|{ref}|{'A/顶'if c['layer']==1 else'B/底'}|{p['padNumber']}|{p.get('net')or'无网络'}|{p['x']*.0254:.3f}, {p['y']*.0254:.3f}|\n"
text+='''
## 样板验收顺序

1. 裸板检查：按最终Gerber/CAM、钻孔和板厚核对；检查开短路、细间距阻焊、开关禁铜区及丝印阴极条。
2. 焊接后未上电：显微镜检查桥连、极性、裸露焊盘；测VBUS、SYS、3V3对地是否异常短路。测量结果入实测记录，不能把模型验证填进此栏。
3. 使用限流电源分阶段供电；首次不盲接未知电池/大负载。确认各路电压、电流、温升与复位行为，再做固件和USB枚举。
4. USB：不同线材/主机枚举、下载、复位及供电切换；需要示波器/协议条件时检查边沿/眼图。当前DRC与长度匹配不代表已测得90Ω或通过USB一致性认证。
5. 电池/充电：按实际NTC曲线、保护板OCP、充电电流/电压/热限值及固件配置逐项核验。尚未冻结的实物输入不填“通过”。
6. 扬声器与马达：确认阻抗/额定功率、LRA/ERM规格与DRV2605配置，然后验证峰值电流、启动/堵转或振动效果、音频噪声与整机温升。
7. 装壳检查限高、天线净空、支撑/螺钉与线束干涉。只有实测全部通过后才能讨论产品放行。
'''
(D/'E20C-手工装配与样板验收.md').write_text(text);print('assembly guide generated')

from pathlib import Path
import shutil,json,datetime
ROOT=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘');P=ROOT/'hardware/validation/ai-engineering/20261029-pcb-layout-v03';D=P/'closure/20261102-independent-fixes';C=Path('/tmp/pack-v03-e20-cache');F=P/'manufacturing/20261103-main-r9-e20c-bare-prototype';proof=json.loads((D/'E20C-delivery-package-verification.json').read_text());assert proof['pass']
for f in Path('/tmp').glob('e20_*.py'):shutil.copy2(f,D/'scripts'/f.name)
for f in C.glob('*.json'):
 if not(D/f.name).exists()and f.name.startswith(('E20C-','E20D-')):shutil.copy2(f,D/f.name)
(D/'E20C-阶段截图回放.md').write_text('''# E20C 真实阶段截图回放

- [全程105帧更新版](../../demonstration/PCB-layout-progress-r20.gif)：历史93帧加本轮12帧，非连续录屏。
- [本轮12帧](E20C-真实阶段截图-非连续录屏.gif)：约32.5秒；保留错误、同步和最终验收状态。
- [全程来源清单](../../demonstration/frames-r20.json)、[本轮文件时间/动作/SHA](E20C-GIF-frames.json)。
- [修改前后与验收报告](E20C-修改前后对比与打样验收.md)。

部分API变更没有同期截图；失败与回滚用JSON/脚本留档，不补造画面。04/05文件名带before-3V3，但拍摄已在改动后，不作为受控修改前证据。旧GIF中的HOLD/四层等状态是当时历史；当前版本以E20C最后验收帧和打样入口为准。
''')
readme='''# PACK V0.3 PCB 当前交付入口

**2026-11-03：R9E20C可用于裸板原型试制。整机物理验证尚未完成，未下单。**

- [唯一打样文件及说明](manufacturing/20261103-main-r9-e20c-bare-prototype/README.md)
- [完整交付包 ZIP](manufacturing/PACK-V03-R9E20C-裸板试制交付包.zip)
- [群聊意见修改方案、前后对比与验收](closure/20261102-independent-fixes/E20C-修改前后对比与打样验收.md)
- [105帧真实阶段GIF（非连续录屏）](demonstration/PCB-layout-progress-r20.gif)
- [本轮任务、失败、恢复点](closure/20261102-independent-fixes/任务归档.md)
- [嘉立创唯一交付工程](https://pro.lceda.cn/editor#id=99387c22eda1480dbc72a11b2276c97f)

主板仍为2层24×94.5×1.2mm。13项库匹配全部闭环，原生完整SCH/PCB均0；规则没有放宽/屏蔽，真实MPN和供应商编号保留。Fable5.1实际复审、完整工程重新导入和V4.1.93复查通过。

只上传该打样目录的 `PACK-V03-R9E20C-2L-FAB-CAM.zip`。其他manufacturing目录、R9E19、E20实验项目和99归档片段都是历史/恢复/验证来源，不混用其Gerber。原R9E19原生几何未被本轮覆盖。

裸板试制允许进行实体验证，不代表USB、充电、负载、焊接、EMC和装壳已通过。按键板layout本轮仍暂停。
''';(P/'README.md').write_text(readme)
(P/'manufacturing/当前打样入口.md').write_text('# 当前打样入口\n\n2026-11-03：只使用 [R9E20C裸板试制包](20261103-main-r9-e20c-bare-prototype/README.md)。[完整ZIP](PACK-V03-R9E20C-裸板试制交付包.zip)。\n\n其他同级目录为历史或过程文件。原生工程及相关封装、BOM/CPL、原生/CAM差分、Fable复审和校验值都在新交付目录内。实体整机未验证。\n')
for name in ['20261102-main-r9-e20-candidate','20261102-main-r9-e19-hold']:
 path=P/'manufacturing'/name/'README.md';prior=path.read_text()if path.exists()else'';banner='> 2026-11-03：此目录已归档，勿用于新订单。当前唯一主板打样版本为 [R9E20C裸板试制包](../20261103-main-r9-e20c-bare-prototype/README.md)。以下保留当时历史状态。\n\n';path.write_text(banner+prior)
entry='''

## 2026-11-03 E20C最终里程碑：原生13项清零、裸板试制交付

[前后对比与验收报告](E20C-修改前后对比与打样验收.md)、[唯一打样包](../../manufacturing/20261103-main-r9-e20c-bare-prototype/README.md)、[全程105帧回放](../../demonstration/PCB-layout-progress-r20.gif)。本轮从用户群聊三张图评估并执行USB回环/过孔、VBUS长叠置、3V3瓶颈和丝印修复，维持双层及手工焊接方向。

- 13项真实库匹配通过原生目录关联+7个真实特殊实例闭环，不改真实MPN，不放宽或屏蔽规则。全73件先取得原生0，再做65实体主板分配。保存关闭重开、完整工程独立重导入与269物理焊盘核验全部通过。
- 最终裸板交付完整EPRO2，不再使用只含当前页的getDocumentFile作“完整原理图”。原生封装ELIBZ2有26活动封装+5继承底库；全部几何与工程内嵌库相同。独立整包导入工程e2219daca505415e9a0e0d57bbb42d32也取得SCH/PCB0。
- 原生整包原始文本比编辑器源多5条亚微米历史线段及默认记录；直接逐文本断言曾失败。真实再导入后，除DOCHEAD外所有编辑器源字段、规则、焊盘相同，证实为加载表示差异。没有删原始记录伪造一致。
- 原生Gerber6制造层跨导出几何差0，不能声称字节一致。仅两面丝印经过CAM裁剪，65位号和D1阴极条保留；相对同次native其余15文件字节一致。第一次SW5移孔撞I2C，第二次孔距违规，都未采用；最后删冗余孔、保留邻近接地孔，三开关禁铜区0。
- Fable最终复核第一次触及16轮上限，退出1，不算通过；随后定点复核exit0/model_verified=true。实际U10 GTS测得0外扩，撤回0.0508mm及“0走默认”假设，再用真实Fable补审支持裸板试制。U6约0.051mm对TI0.05MAX名义差异保留。VBUS残余既有2.2mm也有额外1.4mm边缘叠置，已明确补入报告；不宣称SI实测。
- D1手工装配阴极不清楚，原生增加底丝印竖条并独立验CAM缺失0；未改铜、网络或器件。装配图按真实焊盘编号，底面按元件观察面镜像，包含接口网络表。
- 工程简介首次超100字保存被平台拒绝，缩短后成功。导出字节注入首次触发网关60KiB请求上限，未执行；改用原生File对象在平台内部完整导入，保存实际同一文件做交付。未放宽网关或DRC规则。
- 刷新页面后实际加载V4.1.93；hash导航只改地址而未切工程，随后完整reload、API Gateway重连，核对身份后再验SCH/PCB0。主板65件/269焊盘及完整73件网表与已验收版本相同。实际UI检查截图13/14有0错误结果；工程名/Board/SCH/PCB均明确“裸板试制”。
- 最新12帧真实截图GIF已制作，追加历史93帧得到105帧全程回放；非连续录屏，缺录、误命名前后图已披露。图片由真实屏幕或CAD/CAM数据生成，二者明确区分。
- 原R9E19几何、旧候选和失败证据均保留。没有发邮件、没有发群消息或下单；第三方聊天仅作为待核实输入。
- 本项目根目录不是Git仓库，未初始化/提交。私有白名单同步已预览，现有归档有1个历史待推送commit；远端private核验HTTP404，且预览含本任务外旧材料，因此未混合提交/推送，保留本地完整交付与待同步状态。

放行范围只有裸板原型试制。实体焊接、USB枚举/边沿、充电及NTC/电池保护、扬声器/马达负载、热/EMC、装壳公差继续待实测。
'''
with(D/'任务归档.md').open('a')as f:f.write(entry+'\n工厂CAM SHA256：`'+proof['factory_zip_sha256']+'`；完整交付ZIP SHA256：`'+proof['bundle_sha256']+'`。\n')
# preserve all existing chronology; add a current dated index
index=ROOT/'docs/engineering/09-项目全程归档与AI-EDA踩坑.md';s=index.read_text();line=s.index('\n');s=s[:line+1]+'''\n> 最新PCB交付（2026-11-03）：[R9E20C裸板试制包](../../hardware/validation/ai-engineering/20261029-pcb-layout-v03/README.md)。13项库匹配原生清零、双层DRC0、Fable5.1闭环及完整工程导入通过；实体产品未放行。下方早期HOLD状态保留为历史。\n'''+s[line+1:];s+='''\n\n### E20C 原生库匹配闭环与群聊意见修复（2026-11-03）\n\n[对比验收](../../hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes/E20C-修改前后对比与打样验收.md)、[执行/失败/恢复档案](../../hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes/任务归档.md)、[105帧回放](../../hardware/validation/ai-engineering/20261029-pcb-layout-v03/demonstration/PCB-layout-progress-r20.gif)。\n\n延续EDA-005/011/020/026/028/029：原生实例编辑后必须保存重开验证；不得用库匹配0替代原厂几何/CAM。所有269物理焊盘含重复编号分别检查；完整工程导出与单页导出区分；EPRU历史记录与编辑器加载源、Gerber文本与制造几何分开验收。完整包再次重导入SCH/PCB0；网页升级V4.1.93再验0。Fable轮次超限不算通过，随后真实重审；U10先前mask默认假设被实际GTS0外扩纠正。裸板原型可试制，实体测试仍待办。\n''';index.write_text(s)
kb=ROOT/'docs/engineering/03-踩坑库.md';s=kb.read_text();s+='''\n\n## 2026-11-03 E20C补充：匹配警告、完整导出和制造证据\n\n延续既有EDA-005/011/020/026/028/029，不重复分配新ID。[实际失败、修复和恢复点](../../hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes/任务归档.md)。\n\n1. 原理图真实目录关联与PCB原生特殊实例可以分开维护，但不能伪造META.source；必须验证实例真实存在、原厂几何、网络/MPN、原生同步及独立重导入。本例7实例、13项警告闭环，不据此保证其他平台版本。\n2. getDocumentFile对原理图只导出当前页；完整交付使用getProjectFile，再验证页所属、板级关联及实际导入。copySchematicPage之前实际加载来源页，本例先未加载时无返回，加载后复制成功。\n3. 全EPRU可能保留编辑器加载时归一化的历史极短线段/默认记录；原始JSON直接比较失败不应忽略，也不应立刻认定铜变更。本例同一完整包再次导入，除了DOCHEAD全部源字段/规则相同，269焊盘与原生检查均通过才解除疑点。\n4. 铜/阻焊/锡膏制造几何与文本字节分别比较；跨导出光圈和时间戳不同不代表物理变化。丝印CAM修剪必须保留原始输出并验证位号及极性，不能只追求板外墨0。\n5. 模型说source=0走默认不属于实测。直接量GTS发现U10为1:1开窗，撤回0.0508假设；原厂示例上限不能当全制程可焊保证。模型超轮次退出1不算审查完成，后续真实Fable复审结果另留证。\n6. 只改浏览器hash未必切换SPA活动工程；刷新后的版本升级和网关重连都必须重新核对UUID/规则/DRC。本例V4.1.93与旧会话均为0。\n\n[修改前后对比及裸板验收](../../hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes/E20C-修改前后对比与打样验收.md)。不把裸板打样资格延伸为整机充电、USB或装配实测通过。\n''';kb.write_text(s)
status={'revision':'R9E20C','bare_pcb_prototype_release_approved':True,'assembled_product_release_approved':False,'native_zero_required':True,'native_schematic_warnings':0,'native_pcb_drc':0,'rules_relaxed':False,'warnings_suppressed':False,'physical_tests_performed':False,'order_placed':False,'delivery_project':'99387c22eda1480dbc72a11b2276c97f','historical_formal_project':'fcdb968b44ed42aea16e526ed94a0932','delivery_directory':str(F.relative_to(ROOT)),'package_verification':proof};(D/'E20C-current-status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2));(ROOT/'.local').mkdir(exist_ok=True);state=ROOT/'.local/engineering-archive-sync.json'
if state.exists():shutil.copy2(state,D/'previous-archive-sync-state.json')
state.write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'state':'pending_remote_verification_and_scoped_export','repository':'janauto/-','private_check':'gh api repos/janauto/- returned HTTP 404','push_performed':False,'commit_performed':False,'existing_local_ahead_commits':1,'reason':'Cannot verify current private remote; preview contains unrelated earlier task changes, not mixed into a new commit.','local_delivery_complete':True},ensure_ascii=False,indent=2));print('local index, knowledge, task log and pending sync state updated')

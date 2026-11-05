const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong');
const boxes=[[0,1900,700,660,'主控、复位与下载'],[720,1900,700,660,'USB 接口保护与充电'],[1440,1900,700,660,'3.3V 升降压电源'],[0,1220,700,520,'六轴姿态传感器'],[720,1220,700,520,'数字麦克风'],[1440,1220,700,520,'扬声器功放'],[0,680,700,430,'振动马达驱动'],[720,680,1420,430,'左右键与 C 布局背键']];
if((await eda.sch_PrimitiveRectangle.getAll()).length)throw Error('Unexpected existing frames');
for(const[x,y,w,h,t]of boxes){await eda.sch_PrimitiveRectangle.create(x,y,w,h,0,0,'#303030',null,1);await eda.sch_PrimitiveText.create(x+w/2,y-h+30,t,0,'#111111',undefined,24,true,false,false,7);}
await eda.sch_PrimitiveText.create(20,1970,'AI 控制器｜R3 可读性排版｜ESP32-S3',0,'#111111',undefined,24,true,false,false,6);
await eda.sch_PrimitiveText.create(20,200,'阅读说明：模块内实线连接；同名网络标签跨模块相连。\n电源标识在上，接地标识在下。NC 表示经记录处理的未用引脚。\n本版为原理图排版修订，不代表 PCB 布线或实物验收通过。',0,undefined,undefined,12,false,false,false,6);
await eda.sch_PrimitiveText.create(740,200,'接口约定：J2 电池 1 正极 / 2 负极 / 3 NTC。\nJ3 扬声器、J4 马达均为桥接输出，任一端不可接地。\n电池、马达及扬声器的实物规格仍须确认。',0,undefined,undefined,12,false,false,false,6);
await eda.sch_PrimitiveText.create(1450,200,'按键：左 GPIO12，右 GPIO13，语音 GPIO14，绘制 GPIO21。\nSW5 电源管理；SW6 下载；SW7 复位。\n详细电气与布线准入缺口见本轮复验记录。',0,undefined,undefined,12,false,false,false,6);
await eda.sch_Document.save();await eda.dmt_EditorControl.closeDocument(d.tabId);await eda.dmt_EditorControl.openDocument(d.uuid);return{doc:await eda.dmt_SelectControl.getCurrentDocumentInfo(),zoom:await eda.dmt_EditorControl.zoomToRegion(-50,2190,2010,80)};

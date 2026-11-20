# Rhino 导出与胖握把示范（2026-11-18）

## 用户原话

1. 「请你将这一个产品帮我导出，并且在犀牛rhino应用打开。然后根据这个应用再做一版造型比较圆滚胖一点的作为示范案例，也帮我在犀牛打开。」
2. 「那个胖的模型要胖得像个球，并且表面需要做光照渲染以及表面CMF工艺处理。」
3. 「它上面的头部正常，主要是握手处可以做胖一点」
4. 看完 v1：「握手还可以再胖一点。」→ 出 v2
5. 「请你把原版正式版的也同步渲染到犀牛上。」→ 原版按同一套 CMF 和灯光渲染
6. 「再来一个把一只手画上去的误差场景」→ 三版各握一只真实右手、标出指尖离 V/S 键的误差，见 `握持误差场景.md`
7. 2026-11-20「完全几乎变成一个球的手柄，在犀牛里演示」→ 球形版：只留第一版头顶键面，往下整个做成真球面

## 结果

| 文件（`out/rhino/`，不进 Git） | 内容 |
|---|---|
| `第一版改键位_V03K_BT1.6.3dm` | 第一版改键位 MD（V0.3K，板厚 1.6，提交 `88d0f73` 那一版）。45 个零件按类别分图层、按零件上色和写中文名；坐标与 STEP / 出图一致（Y 长轴向上） |
| `胖握把示范_CMF.3dm` | 胖握把示范：第一版头部原样，握把做胖；PBR 材质（CMF）、三点光、投影地面；Z 轴朝上（Rhino 习惯）；「内部参考」图层默认关 |
| `render_fatgrip/01–04*.png` | Rhino 彩现模式截图：前 3/4、背面 3/4、顶面、侧面 |
| `胖握把示范_CMF说明板.png` | 四张渲染 + CMF 表 + 尺寸对比 |
| `胖握把_核对.json` | 尺寸、周长、内部件装入核对 |
| `胖握把示范v2_CMF.3dm`、`render_fatgrip_v2/`、`胖握把示范v2_CMF说明板.png`、`胖握把v2_核对.json` | v2：握把再胖一圈，其余同 v1 |
| `胖握把_v1_v2_对比.png`、`胖握把_v1_v2_同比例对比.png`（`render_compare/`） | 同机位对比；同比例那张是固定机位、不自动缩放，能直接看出粗了多少 |
| `原版_第一版改键位_CMF渲染.3dm`、`render_v03k/`、`原版_CMF说明板.png` | 原版（V0.3K）按同一套 CMF、灯光渲染；外壳、键帽上材质，其余零件在「内部参考」层隐藏；原版没有分模装饰环。工程用的 `第一版改键位_V03K_BT1.6.3dm` 不动 |
| `原版_v1_v2_同比例对比.png` | 原版 / v1 / v2 三版同比例：握把周长 119 / 183 / 204，头部相同 |
| `球形手柄示范_CMF.3dm`、`render_ball/`、`球形手柄_CMF说明板.png`、`球形手柄_核对.json` | 球形版：同一套 CMF 和灯光；四张渲染 + CMF 表 + 尺寸 |
| `原版_v1_v2_球形_同比例对比.png` | 原版 / v1 / v2 / 球形四版同比例（固定机位） |

v2 数字（`胖握把v2_核对.json`）：外形 63.5×114.2×63.0；握把周长 198–204；颈部 Y74 周长 136；头部不变；内部件全部装得下。

v1 数字（`胖握把_核对.json`）：外形 56.7×114.2×56.8（第一版 52.1×114.2×46.1）；握把周长 178–183（第一版 119–127）；颈部 Y74 周长 128（第一版 91）；头部周长 142.3 两版相同；主板、器件、电池、扬声器、马达都在壳内、不碰壳壁。

球形数字（`球形手柄_核对.json`）：外形 114.2×114.1×114.2（第一版 52×114×46）；球 R 57.1、球心 y=54.8，过头顶键面边沿（y 106.2、半径 25）和底部直径 32 的站立面；赤道周长 359（v2 握把 204）；头顶键面（L/R 键帽、传力件、键孔）同第一版；背面 V/S 键帽贴在球面上（y 58 / 42.5，和前几版同高）；主板、器件、电池、扬声器、马达都在壳内，主板离壁最近 0.3 mm（在底部：内腔底面 y 2.2，主板从 y 2.5 起）。

CMF：前壳云雾白 PC/ABS 细砂纹 VDI 21 + 哑光 UV 漆；后壳石墨灰 PC + 软触感涂层；分模装饰环 6063 铝阳极氧化香槟金细拉丝；键帽曜石黑 PC 高光喷涂 + 镭雕。

## 边界

- 胖握把版是外形与 CMF 示范：内部支架、柱位、键座、传力没有跟着做；最胖处 v1 约 57、v2 约 63.5 mm，手感要打白模试握。
- v1 的 .3dm 在出 v2 时用同一流程重新生成过（之前在 Rhino 里改的材质，彩现模式没跟着更新，和 v2 对比不公平）。
- 渲染是 Rhino 彩现（Rendered）显示模式截图，不是离线光线追踪；光追模式截图试过，只出了第一遍，效果没有更好，未采用。
- 球形版（整机回转成球）做过一版（64×118×64），用户看后改为「头部正常、握把做胖」，已删；2026-11-20 用户明确要「完全几乎变成一个球」，重做成真球（114 mm）。
- 球形版同样只是外形与 CMF 示范：背面 V/S 键帽离里面的开关约 40 mm，键座、传力件都没做；球径约 114 mm，比垒球（约 97 mm）还大，单手握不拢。
- **原版渲染暴露的问题（未修）**：背面 V/S 键左右各一个、共 4 个小圆点，是背键键座的 M2 导孔打穿了后壳外表面。导孔深度按键中心那点的切平面定（止于 s=−1.2），背面是鼓的，在 u=±8.6 处真实外表面比切平面低约 1.7，沿导孔轴线 s=+1…−3 全程没有壳体材料。属于 V0.3K MD（`88d0f73`，`build_v03k.py` 的背键座柱）本身，修法：导孔止点和座柱顶改按局部外表面往里留 ≥1.0。

## 重建

```
# 1. V0.3K 按零件导出 STEP + 清单
/Applications/FreeCAD.app/Contents/Resources/bin/python scripts/export_rhino.py <V03K FCStd> <part_meta.json> ~/rhino_bridge/v03k_BT1.6 --skip TAIL_V_RAW
# 2. 胖握把示范（几何 + 核对 + STEP + CMF 清单）
/Applications/FreeCAD.app/Contents/Resources/bin/python scripts/build_fatgrip_demo.py <V03K FCStd> --var v2 --out ~/rhino_bridge/fatgrip_v2   # v1 用 --var v1；球形用 --var ball --out ~/rhino_bridge/fatgrip_ball
# 3. 在运行中的 Rhino 8 里导入、存 .3dm（参数写 ~/rhino_bridge/job.json）
"/Applications/Rhino 8.app/Contents/Resources/bin/rhinocode" script ~/rhino_bridge/rhino_import.py
# 4. 打开 .3dm 后截渲染图（参数写 ~/rhino_bridge/render_job.json；新打开的文档第一次截会是线框，再跑一次）
"/Applications/Rhino 8.app/Contents/Resources/bin/rhinocode" script ~/rhino_bridge/rhino_render.py
# 5. 说明板
/Applications/FreeCAD.app/Contents/Resources/bin/python scripts/cmf_board.py --var v2      # 另出 v1/v2 同机位对比
# 原版：配 CMF 清单后同 3、4 步导入渲染，再出说明板和三版对比
python3 scripts/cmf_manifest_v03k.py ~/rhino_bridge/v03k_BT1.6/manifest.json ~/rhino_bridge/fatgrip_v2/manifest.json ~/rhino_bridge/v03k_BT1.6/manifest_cmf.json
/Applications/FreeCAD.app/Contents/Resources/bin/python scripts/cmf_board.py --var orig
# 球形：同 3、4 步（对比用的两张 ball_侧面 / ball_前三分之四 要按 1000×1200 截，和 render_compare 里那几张同尺寸），再出说明板和四版对比
/Applications/FreeCAD.app/Contents/Resources/bin/python scripts/cmf_board.py --var ball
```

`rhinocode script` 跑的是 `~/rhino_bridge/` 下的副本，`scripts/` 里是存档。

## 踩到的坑

| 现象 | 原因 | 处理 |
|---|---|---|
| 脚本没报错也没输出 | Rhino 没开任何文档时 `scriptcontext.doc` 是 None | 用 `RhinoDoc.CreateHeadless` 后台文档导入、存盘，再 `open -a "Rhino 8"` 打开 |
| 脚本卡死，后续脚本全排队 | 脚本里 `RunScript('_-Close')` 进了等输入的命令行 | 在 Rhino 面板点「取消」解开；关窗口改用窗口关闭按钮，不在脚本里调命令 |
| 截图是线框 | 新打开的文档还没生成渲染网格 | 截第二次；显示模式按英文名 `Rendered` 找 |
| 第一版加胖后外壳 STEP 是空的 | 光顺放样（非直纹）的壳做 `common` 分壳失败 | 改成环之间插密 + 直纹放样，分壳失败时退回两刀减 |
| 正面一片死白 | 主光和机位同向，正面被打平 | 主光挪到左上侧，补光、轮廓光调弱且不投影（已写回 rhino_import.py） |
| 在 Rhino 里改了材质，彩现图没变 | 彩现模式用的渲染材质没跟着 `Materials.Modify` 更新 | 改参数后重新导入生成 .3dm |
| 两版对比看不出粗细 | 每张都缩放到铺满画面 | 对比图用固定机位、不自动缩放 |
| 球形外表面一圈圈横向光带；插密到 0.6 mm 反而成了碎斑 | 用截面放样近似球面，直纹面在大曲率处有折角；条带太细时 Rhino 渲染网格出噪点 | 球形改用真球面（`makeSphere` 截断）+ 第一版头顶键面那一截放样 |
| 球形后壳分成两块 | 键面那截和截断球只在一个共面圆上相接，合并没合上 | 键面那截从 y=103.7 起放样，和球体重叠一段再合并 |
| 球形报告里高 116.4 | FreeCAD 对球面算包围盒按没裁剪的整球 | 尺寸改用三角化后的点算（114.1） |
| 四版对比里球显得比例不对 | 球形截图 1600×1200，前几版对比图是 1000×1200，画幅不同视野不同 | 对比用的两张按 1000×1200 重截 |

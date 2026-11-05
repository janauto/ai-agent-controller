# 离线失败试验，仅供复盘

此目录没有可发板的布线结果，不得将 JSON 导入正式板。所有脚本基于 geometry.json，保留当时 `/tmp/pack-v03-e21-cache` 入口以便复现；恢复时复制本目录输入到该临时目录，并先审查脚本，不得直接运行包含原生写入的 gateway/build_patch。

`route_audio.py` 是最后的几何搜索器；`four_net*`、`five_net.py`、`six_net*`、`move_r4*`、`layout_trial.py` 为不同失败尝试。`latest-route-plan.json` 仅为最近一次部分连通计算，可能来自中断的试验。`plan.png`、`zoom.png` 为离线计算图，不是原生编辑器截图。所有路径都未被原生 DRC 验收。

# Fable 5.1 阶段反馈处置（未放行）

原复审及执行身份见 `../../../reports/fable51-e24-stage-routing-review.md` 和同前缀 execution.json，实际模型 claude-fable-5-1、退出0。以下为修改事实，不替代最终审查。

1. R16.2最近角点：按建议调整BCLK三段线，最小同层及XY距离均变为0.527532447mm。线长不增，过孔不增。原生重铺后0，保存重开0。检查 `checks/E24-layer-aware-USB-metrics.json` / `checks/E24-stage-final-verification.json`。
2. 原报告引用了未采用的 `E24-local-ground-bridge-plan.json`。此前真实采用 `E24-local-ground-clean-plan.json`，0.25mm、3条直线加过孔，非0.16mm阶梯；这轮已将该处及相连小段共4条线加宽至0.5mm，保持既有过孔。原生0，重开0，actual source提取见 `checks/E24-stage-final-verification.json`。没有删除原审稿或失败草稿。
3. 对两处额外地岛做真实POURED图诊断，见 `checks/E24-ground-island-audit.json`。它们含真实器件地脚，不能删碎铜了事。C22连接USB_VBUS_SENSE，不是麦克风去耦。离线图中USB安装焊盘额外分组是解析限制，native DRC才是连接判据。
4. 改善功放支路：把离线路由中过孔代价从2.5提高到8（仅搜索代价，不是原生电气规则），新路径37.66mm/6过孔，替代旧试改39.77mm/8过孔；在当前板保留后续BCLK和0.5mm地桥修复的前提下，按真实ID差异替换已验证。原生出现2项地连接错误；仅补回一条0.25mm短地连接后恢复0。此前按键区域的另一条短地桥已不再需要。新的全网线长/过孔见 `checks/E24-latest-layer-aware-USB-metrics.json`，最新原生0见 `checks/E24-amp-ground-bridge-repour.json`，保存重开见 `checks/E24-amp-improved-reopen.json`。
5. 回流评估仍未关闭：连通及加宽不是高频回流/EMC实测。WS MCU段仍有约8.3mm长跨层并行，原报告提议风险接受未被用户授权，也没有据此放行。当前WS时钟48kHz仅是假设，项目实际固件采样配置未在此复核，不能拿该数值替代上升沿分析。
6. 保持双层、当前原理图/GPIO、器件位置/BOM/封装/板框/原生规则。没有用未完成的GPIO47、R16移位、局部跨USB或多网联合试探覆盖当前零DRC版本。所有失败与原生修复继续保留。最终CAM/实体测试未运行，继续HOLD。

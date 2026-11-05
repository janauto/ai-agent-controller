# 研究与历史报告工具

从项目根目录执行：

```sh
python3 scripts/research/fetch-product-shots.py --dry-run
python3 scripts/research/build_review_pdf.py --help
```

`fetch-product-shots.py` 仍读取 `output/AI键盘-市场与产品调研.html`；省略 `--dry-run` 会下载该报告的产品图片并改写报告。

`build_review_pdf.py` 的 `--six-view`、`--grip-view`、`--brief` 使用显式输入路径，历史输入现位于 `archive/20260908-id01-research/`，默认 PDF 输出路径保持不变。此工具生成历史 ID01 评估材料，不生成 PCB 制造文件。

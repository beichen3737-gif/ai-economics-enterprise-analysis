# 企业经营分析
打开 [已执行的 Notebook](第一题-企业经营分析.ipynb) 查看八个小题的题目、代码、输出和解释。直接打开 [中文 HTML 报告](企业经营分析报告.html) 可阅读四项研究结论。请保留报告旁边的 outputs/ 目录，其中含图表、CSV 汇总与合格面板。CSV 中收入等五项金额统一为万元，人均收入为万元/人，比率是小数；HTML 中带 % 的数值已换算为百分数。

## 数据与复现
从课程发放的“期末大项目-社科院-学生材料.zip”解压原有 第一题/data/，将完整 data/ 放回本项目根目录，与 Notebook 同级。文件名为 financial_batch_1.csv、financial_batch_2.xlsx、enterprise_registry.csv、enterprise_profile_history.xlsx、entity_crosswalk.csv、key_enterprise_history.xlsx、financial_indicators.csv。raw 数据不入库，提交包仅带分析结果。

本次 Python 3.12.7，pandas 2.2.2，openpyxl 3.1.5，NumPy 1.26.4，matplotlib 3.9.2，nbformat 5.10.4，nbclient 0.8.0，ipykernel 6.28.0。复跑和验证还使用 beautifulsoup4、lxml 和 Pillow；在本题目录中执行下列命令。Windows 图形优先使用 Microsoft YaHei 字体。

```powershell
python -m pip install -r requirements.txt
python scripts/run_notebook.py
python -m scripts.verify_results
```

也可用 VS Code 的 Jupyter 扩展打开 Notebook，选择同一 Python 环境，重启内核并运行全部单元格。数据路径从本题目录解析。脚本模式启动全新 Jupyter 内核并保存输出。核对后的输出表由本次运行覆盖。

## 工作与检查
项目以合成教学数据重建企业年度样本。核心实现位于 scripts/clean.py、panel.py、analysis.py、replay.py 与 report.py，Notebook 在题面对应步骤实际调用。由 Codex 在本次委托中实施清洗、版本判断、指标、两次历史回放和本地核验。学生可从第 4 小题两种 ROE、原表案例和第 8 小题简表独立回查。主要取舍与复查位置见 [过程记录](notes/过程记录.md) 和 [迭代经验](notes/lessons.md)。本地 Git 历史见根目录的提交记录。

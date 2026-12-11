# 企业年度数据重建与经营分析
Notebook 是作答入口。原始表从 data/ 读取，函数在 scripts/，合格面板、汇总、案例和图存入 outputs/。报告在项目根目录。
## 一、工作流组织（Workflow Orchestration）
### 1. 复杂任务先规划（Plan Mode Default）
先读 notes/task-brief.md 和 notes/plan.md，确定数据单位、两种时间与输出粒度。
### 2. 子代理策略（Subagent Strategy）
同一截止日内的匹配、版本、指标顺序相依。由当前工作台按顺序衔接，并保留可查的调用与输出。
### 3. 自我改进（Self-Improvement Loop）
把导致漏选、错配或错误解释的情况及验证结果登记在 notes/lessons.md。
### 4. 完成前验证（Verification Before Done）
验证年度键唯一，逐行核对连接前后的报告、金额、员工数。在三个截止日分别运行，报告引用实际输出。
### 5. 兼顾简洁与合理实现（Demand Elegance (Balanced)）
三个截止日复用一套构建函数。原值、缺失原因和来源位置须足以复核。
### 6. 主动定位并修复（Autonomous Bug Fixing）
逐条回查异常原值，区分输入异常、日期不可见和代码错误。保留失败与修正经过。
## 二、任务管理（Task Management）
### 7. 先写可执行计划（Plan First）
按项目规则、四步清洗、版本选择、指标、统计、回放、报告安排阶段。
### 8. 核对计划并跟踪进度（Verify Plan, Track Progress）
每阶段完成后核对记录数及关键例，使用真实 Git 提交记录进度。
### 9. 说明改动并记录结果（Explain Changes & Document Results）
将实际工作台请求、响应摘要及复现命令放入 notes/。Notebook 留存逐步输出。
### 10. 整理经验（Capture Lessons）
在 notes/lessons.md 说明错误会改变哪一项样本或指标，并写出可复用的检查。
## 三、核心原则（Core Principles）
### 11. 简单优先（Simplicity First）
每个企业年度一行。只按题设阈值和缺失规则处理。
### 12. 查明根因（No Laziness）
缺失的原表指标与超限分开计数；保留同号不等价、支链、未来披露等异常依据。
### 13. 最小影响（Minimal Impact）
原表只读并排除出 Git 和 ZIP。四项指标各用自己的有效样本。

# 核对与验收

1. 审阅状态、暂存和未暂存差异、新增、删除和重命名。保留用户无关工作。对照批准计划，越界立即停下。
2. `python -m tools.architecture.generate` 后运行 `python -m tools.dev.plan_check --check-scope` 和 `python -m tools.dev.verify`。这已包含架构校验和生成一致性。缺少的业务检查另跑。查看失败或跳过原因，未经观察不得报通过。
3. 只暂存已审阅的任务内容。运行 `python -m tools.dev.plan_check --check-scope --staged`、`git diff --cached --check`、`git diff --cached --stat`。确认工作区与试用版本一致。
4. `python -m tools.dev.change_report --html --brief` 产出任务地图。可用 `--test-result` 补录实测。给出“功能 / 预计 / 实际 / 依据 / 待核实”短表和可点击图，说明范围外、间接影响、未动、共享文件、依赖、数据与部署变化。附测试、计时、复用和跳过项。
5. 为界面项目提供可打开的入口、操作、预期结果和边界情况。其他项目给可复现命令和预期输出。按 00 请求本人验收。修正后重新验证和验收。

6. 交付前用 `python -m tools.dev.doctor` 检查工作树和双钩子。模板核对版本递增与本地、远端标签冲突。在用户验收前用隔离仓库验证发布，不在真实仓库预建标签。向用户说明最终确认将直接执行，成功或失败以窗口及 Git 实际结果为准。

# 核对与验收

1. 检查 `git status --short`、未暂存和已暂存差异、新文件内容。逐项核对计划，特别关注共享文件、删除、重命名、未知功能和独立的配置修改。
2. 依次执行 `python -m tools.architecture.generate`、`python -m tools.architecture.validate`、`python -m tools.architecture.generate --check`、`python -m tools.dev.plan_check --check-scope` 和相关测试。
3. 运行 `python -m tools.dev.change_report --html`。可重复用 `--test-result` 记录已经观察到的命令与结果。核对原依赖报告和当前结果，补充实际的依赖、接口、数据、部署变化。报告中标明失败、跳过、未覆盖语言和未核实影响。
4. 给用户一张“功能 / 预计 / 实际 / 证据 / 待验证”表，附地图入口。遇到范围外内容立即停下。确认新发现的行为是否需要重新审批。
5. 为界面项目提供可打开的测试入口、操作步骤、预期结果和边界情况。无界面项目给可复现输入、运行命令及预期输出。不要把自动测试当作用户体验确认。
6. 按 00 只暂存已审阅的任务文件，运行 `python -m tools.dev.plan_check --check-scope --staged`，展示 `git diff --cached --stat`，停下等本人验收。验收不通过时按原批准范围修正，重新验证并再次等待。

# 从需求到验收

遵循 [.agent/PROTOCOL.md](../PROTOCOL.md)。一次只推进到下一个人工决策点。

1. 只读检查当前工作树、分支和已有改动，按 01 勘察。L1 见正文。
2. 展示计划、预计影响图和验收步骤，调用 `python -m tools.dev.terminal plan` 打开用户终端，等待本人批准。
3. `python -m tools.dev.plan_check` 通过才按 02 实施。每批立即检查范围，越界停下重审。
4. 按 03 核验，暂存已审阅的任务文件，给出差异图、风险和体验入口。调用 `python -m tools.dev.terminal accept`，等本人试用和验收。
5. 复核验收，执行 `python -m tools.dev.pre_commit`。成功后按用户授权提交。没有推送授权就保留本地提交。需要单独授权时按正文打开推送终端，实际推送必须经过 pre-push。
6. 仅在所选交付全部成功后执行 `python -m tools.dev.finish`。报告提交号、实际远端结果和归档状态。部署另行审批。

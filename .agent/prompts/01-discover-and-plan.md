# 只读勘察与计划提示词

你现在处于计划模式。不要修改业务代码或架构源文件。

1. 阅读 `.agent/PROTOCOL.md`（仓库根 `AGENTS.md` 为入口）、`architecture/project.yml`、`architecture/modules.yml`、`architecture/constraints.yml`、相关 ADR，以及相关源码与测试。
2. 复述业务目标与非目标。
3. 识别受影响的模块 ID。把包含关系（父子）与实际依赖关系分开。
4. 追踪直接影响与下游影响：依赖、数据契约、对外接口、持久化、外部服务与测试。
5. 明确列出不确定项与静态分析的盲区，不要靠猜测补全。
6. 创建或更新 `.agent/plans/active.json`，包含：
   - `task_id` 与 `title`；
   - 简明的 `summary`；
   - `approved_modules`（此处只是提议，尚未获批）；
   - `allowed_paths`；
   - `expected_dependency_changes` 与 `expected_interface_changes`；
   - `risks`、`non_goals`，以及可度量的 `acceptance_criteria`。
7. 报告：预计改动的模块/文件、明确不在范围内的文件、风险、需要运行的测试、需要更新的架构产物、未解决的问题。
8. 停下等待。用户必须审阅计划，并由其本人运行 `python -m tools.dev.approve_plan`。

不要创建 `.agent/plans/approval.json`。不要修改业务代码。

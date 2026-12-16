# AI 开发治理协议（入口）

本仓库采用"先计划、后实施"、以架构为先的开发流程。

**完整协议正文在 `.agent/PROTOCOL.md`，所有 Agent 在制定计划或编写代码前必须先读它。** 本文件只做入口和摘要，两者不一致时以 `.agent/PROTOCOL.md` 为准。

## 最小摘要（详版看正文）

- 先读：`.agent/PROTOCOL.md`、`architecture/project.yml`、`architecture/modules.yml`、`architecture/constraints.yml`。
- L2 / L3 任务：先做只读勘察 → 写 `.agent/plans/active.json`（`status` 为 `pending_approval`）→ 呈现计划后**停下**，等用户本人运行 `python -m tools.dev.approve_plan`。
- 未获批准前不得修改业务代码；只能改已批准的模块与 `allowed_paths`；越界要先改计划重新审批。
- 完成后运行 `python -m tools.architecture.validate`、`python -m tools.architecture.generate --check`、`python -m tools.dev.plan_check --check-scope` 与相关测试，并按正文出变更报告。
- 绝不代替用户审批；不得修改生成物来让检查通过。

## 流程入口

一次完整的"需求 → 批准 → 实施 → 提交 → 归档"流程见 `.agent/prompts/00-orchestrate.md`。

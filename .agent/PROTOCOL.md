# AI 开发治理协议（正文）

本文件是协议的**唯一权威来源**，放在 `.agent/PROTOCOL.md`，不与项目根目录容易重名的文件（`AGENTS.md`、`README.md`）争位置。仓库根的 `AGENTS.md` 只是入口与摘要，两者不一致时以本文件为准。

本仓库采用"先计划、后实施"、以架构为先的开发流程。

## 必读材料

在制定计划或编写代码之前，先阅读：

1. `README.md`
2. `architecture/project.yml`
3. `architecture/modules.yml`
4. `architecture/constraints.yml`
5. 相关模块文档与源代码

## 任务分级

- **L1**：注释、拼写、格式调整，或孤立的非行为性改动。简要说明改动范围，运行相关检查即可。
- **L2**：业务行为、API、模块接口、依赖、测试或配置。修改业务代码之前，必须提交书面计划并获得用户明确批准。
- **L3**：新增/删除/拆分/合并模块、跨模块重构、持久化或对外契约变更。必须提供影响面分析、迁移与回滚考虑，并获得用户明确批准。

不确定属于哪一级时，按更高的级别处理。

## 先计划，后实施

每一个 L2/L3 任务都必须：

1. 先做只读的仓库勘察。
2. 识别受影响的业务能力与模块 ID。
3. 分别识别"父子包含关系"与"依赖关系"，两者不可混为一谈。
4. 识别直接受影响与下游受影响的模块、API、数据契约与测试。
5. 列出预计改动的文件、新增依赖、风险、非目标与验收标准。
6. 创建或更新 `.agent/plans/active.json`，把 `status` 置为 `pending_approval`。
7. 把计划呈现给用户，然后停下。在用户通过本项目的审批流程批准之前，不得修改业务代码。

用户的审批方式是：审阅计划后，由用户本人运行 `python -m tools.dev.approve_plan`。绝不可代替用户创建、修改或删除 `.agent/plans/approval.json`。

## 范围控制

- 只修改已批准的模块 ID 与允许的路径。
- 如果实施需要额外模块、新依赖、接口变更或更大的文件范围，停下来，重新提交计划并重新审批。
- 不得悄悄扩大范围，也不得做与任务无关的重构。
- 依赖方向必须符合 `architecture/modules.yml` 与 `architecture/constraints.yml` 的定义。
- 不得把父子包含关系，当作任一方向可以导入的许可。
- 若所用工具没有编辑期门禁（目前只有 Claude Code 通过 `.claude/settings.json` 接入 `approval_gate`），则每完成一批改动就立即运行 `python -m tools.dev.plan_check --check-scope`，不要等到提交前才检查。

## 架构即代码

- `architecture/modules.yml` 是模块身份、归属、层级、职责与允许依赖的唯一事实来源。
- 代码中的静态依赖由扫描器独立得出。不得为了让检查通过就直接改架构台账而不解释设计决策。
- 代码或架构变化后，重新生成图表：
  - `python -m tools.architecture.generate`
- 校验架构：
  - `python -m tools.architecture.validate`
  - `python -m tools.architecture.generate --check`
- 层级图与依赖图必须保持分开。
- 有意义的结构性决策，按 ADR 格式记录在 `architecture/decisions/`。

## 完成要求

宣布完成之前：

1. 审阅 `git diff`，与已批准的计划逐项比对。
2. 只有当模块边界、归属、职责或允许依赖确实发生变化时，才更新模块元数据。
3. 重新生成图表与依赖报告。
4. 运行架构校验与相关测试。
5. 运行 `python -m tools.dev.plan_check --check-scope`。
6. 出具变更报告，说明实际改动的模块/文件、实际依赖变化、更新过的图表、运行过的测试、失败与跳过的项、与计划的偏差，以及未解决的风险。

未实际执行并观察到结果的检查，不得声称通过。对扫描器不支持的语言，或仅存在于运行时的关系，不得声称依赖已完全覆盖。

## Agent 可移植性

本文件（`.agent/PROTOCOL.md`）是指令的唯一权威来源。各工具专属配置（根 `AGENTS.md` 入口、`.cursor/rules/`、`.claude/settings.json`）只应指向本文件，不得重复策略内容。不得在任何适配文件中削弱这些要求。

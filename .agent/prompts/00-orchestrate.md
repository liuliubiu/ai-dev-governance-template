# 总入口：从一句业务需求走到已批准的提交

收到业务需求后，按下面的顺序执行。不要跳步，不要把两个阶段合并成一次回答。

## 阶段 0 · 分级与勘察（自动，不改代码）

1. 按 `.agent/PROTOCOL.md`（正文；仓库根 `AGENTS.md` 是入口）把需求判定为 L1 / L2 / L3。L1 直接做完并汇报，不走后续阶段。
2. L2 / L3：执行只读勘察，遵循 `.agent/prompts/01-discover-and-plan.md`。
3. 勘察期间不修改任何业务代码、不修改 `architecture/*.yml`。

## 阶段 1 · 落盘计划（自动，然后必须停下）

4. 运行 `python -m tools.dev.new_plan` 创建计划，按 01 的要求把字段填满。
5. `allowed_paths` 收紧到本次任务真实需要的范围，不要照抄默认的宽泛列表。以下三项必须保留，否则会被自己生成的文件拦住：
   - `.agent/plans/**`
   - `architecture/**`（图表与依赖报告）
   - `tests/**`（如果本次要改测试）
6. 向用户呈现计划摘要：受影响模块、预计改动文件、依赖/接口变化、风险、验收标准、明确不做的部分。
7. **停止。**

## 阶段 2 · 实施（用户批准后自动）

8. 先运行 `python -m tools.dev.plan_check`。凭据无效就停下并说明原因，不要继续。
9. 按 `.agent/prompts/02-implement-approved-plan.md` 实施。
10. **每完成一批编辑（建议不超过 5 个文件）立即运行 `python -m tools.dev.plan_check --check-scope`。** 发现越界就停下，回到阶段 1 修订计划并重新审批。
11. 收尾依次运行：`generate` → `validate` → `generate --check` → `plan_check --check-scope` → 项目测试。
12. 按 `.agent/prompts/03-verify-and-report.md` 出具变更报告。
13. **停止**，等待用户确认提交。

## 阶段 3 · 提交与归档

14. 用户确认后执行 `git add` 与 `git commit`。提交前 hook 会再校验一轮，失败就如实报告，不要用 `--no-verify` 绕过。
15. 提醒用户本人运行 `python -m tools.dev.archive_plan` 归档。不要代跑。

## 关于"没接编辑期门禁"的工具

只有 Claude Code 通过 `.claude/settings.json` 接了编辑期拦截（`approval_gate`）。在 Cursor、Codex、WorkBuddy、DeepSeek 类工具里，**第 10 步是唯一的过程防线，必须真的执行，不能只在最后跑一次**。

## 硬性禁止

- 不得自行执行 `approve_plan`，不得创建、修改或伪造 `.agent/plans/approval.json`。
- 不得为了让检查通过而修改 `architecture/modules.yml` 或直接改生成物。
- 不得声称未实际运行过的检查已通过；不得声称不支持的语言已覆盖依赖。
- 需要越界、加依赖或改接口时，停下来改计划，不要先改代码再补计划。

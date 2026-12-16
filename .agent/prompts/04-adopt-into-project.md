# 让 Agent 引入模板时的提示词

把下面整段发给 Agent（填入尖括号里的参数后）。核心：**先 dry-run → 停下等确认 → 再执行 → 逐项校验 → 异常立即回报**。

```text
你把 AI 开发治理模板引入当前项目，只做到"可回退"的引入。严格按步骤，每步先贴输出再继续。

参数：项目根 <PATH>；模板 <模板目录 或 GitHub 仓库 @ 版本>；模式 <shared | local>。

全程遵守：
- 不执行 git add / git commit / git push；不用 --force；不修改、不删除任何已存在的文件。
- 遇到"冲突 / 失败"、非零退出或意外输出，立即停下，原样贴出并说明停在哪一步；不要猜测修复。

步骤：
1. 只读检查并汇报：git status --porcelain；git config --get core.hooksPath；ls AGENTS.md .githooks/pre-commit pyproject.toml requirements.txt architecture .agent tools tests scripts src。
2. 运行预演并贴完整输出：sh <模板>/scripts/adopt.sh --target <项目根> --mode <模式> --dry-run
3. 停止，等我回复"确认执行"。此时列出：将新增 N 个、冲突 X 个、跳过 Y 个、需要我决定的点。
4. 我确认后，去掉 --dry-run 再执行一次。
5. 逐项校验并贴结果：python -c "import yaml"；git config --get core.hooksPath；git status --short；python -m tools.architecture.validate；python -m unittest discover -s tests
6. 第 5 步任一项失败，或 git status 出现预期外的文件：停止并回报，不继续。
7. 最后分三段汇报：新增了什么 / 冲突和跳过了什么 / 还缺什么才能生效（AGENTS.md 是否被跳过、钩子是否接上、PyYAML 是否要装）。需要 pip install PyYAML 时先问我。
```

## 使用说明

- `adopt.sh` 自身已是事务式的：预检不通过不会写任何文件，执行中途失败会按清单回滚；提示词里的第 3 步“停下等确认”是第二道保险。
- 引入完成后可直接让 Agent 运行体检：`python -m tools.dev.doctor`（或先 `pip install PyYAML`）。
- 提示词不能替代权限约束：有 shell 权限的 Agent 理论上仍可加 `--force`。要更稳，由你本人跑 `--dry-run` 并在执行前核对输出。
- `--mode local` 不会改动已跟踪的 `AGENTS.md`，本机使用时在会话开头让 Agent 先读 `.agent/PROTOCOL.md` 即可。

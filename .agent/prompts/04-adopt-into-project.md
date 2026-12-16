# 让 Agent 引入模板时的提示词

把下面整段发给 Agent（填入尖括号里的参数后）。核心：**先 dry-run → 停下等确认 → 再执行 → 逐项校验 → 自动完成适配并就绪 → 停下等第一条业务需求**。

```text
你把 AI 开发治理模板引入当前项目，并把它适配到"可开工"状态。严格按阶段和步骤执行，每步先贴输出再继续。

【参数】
- 项目根：<本地绝对路径，例如 D:/work/my-app；要引入模板的业务项目根目录>
- 模板目录：<本地的模板目录。手头没有时先执行：
  git clone --depth 1 https://github.com/liuliubiu/ai-dev-governance-template.git <临时目录>
  默认分支就是最新版；adopt.sh 已内置默认仓库与版本 tag，命令行不用再传仓库地址或版本号>
- 模式：<shared（团队共享）| local（仅本机使用）>

【第一阶段：引入（只做到可回退）】
全程遵守：
- 不执行 git add / git commit / git push；不用 --force；不修改、不删除任何已存在的文件。
- 遇到"冲突 / 失败"、非零退出或意外输出，立即停下，原样贴出并说明停在哪一步；不要猜测修复。

1. 只读检查并汇报：git status --porcelain；git config --get core.hooksPath；ls AGENTS.md .githooks/pre-commit pyproject.toml requirements.txt architecture .agent tools tests scripts src。
2. 运行预演并贴完整输出：sh <模板目录>/scripts/adopt.sh --target <项目根> --mode <模式> --dry-run
3. 停止，等我回复"确认执行"。此时列出：将新增 N 个、冲突 X 个、跳过 Y 个、需要我决定的点。
4. 我确认后，去掉 --dry-run 再执行一次。
5. 逐项校验并贴结果：python -c "import yaml"；git config --get core.hooksPath；git status --short；python -m tools.architecture.validate；python -m unittest discover -s tests
6. 第 5 步任一项失败，或 git status 出现预期外的文件：停止并回报，不继续。
7. 第一阶段汇报：新增了什么 / 冲突和跳过了什么 / 还缺什么才能生效。

【第二阶段：适配并就绪（第一阶段无阻塞后自动继续，不需要再等我确认）】
8. 若 `python -c "import yaml"` 失败，执行 `python -m pip install "PyYAML>=6.0,<7.0"`；装不上就停下报告。
9. 通读项目结构（源码目录、语言、现有测试），改下面两处配置；每改一处，先说明依据与改动摘要再写入：
   - `architecture/project.yml`：`source_roots`、`code_extensions`、`ignore_dirs`；
   - `architecture/modules.yml`：按真实模块登记 `id` / `path` / `parent` / `responsibility` / `allowed_dependencies`，删除示例 `core`、`feature_demo` 及对应的示例目录（仅当它们只是模板示例）。
10. 循环执行直到通过：
    - `python -m tools.architecture.validate` → 按报错补登记或修 `allowed_dependencies`（依据 `architecture/generated/dependency-report.json`，只登记设计上合理的依赖）；
    - `python -m tools.architecture.generate` → 重建依赖报告与 Mermaid 图表（`architecture/diagrams/`、`architecture/generated/`）。
    不得为了通过检查而篡改业务代码去绕过，也不得伪造依赖关系；遇到真实设计问题（循环依赖、不该有的依赖）就停下说明。
11. 运行 `python -m tools.dev.doctor`，直到 5 项全部 `[ok]`。
12. 若第一阶段报告过"冲突"且因此妨碍 validate / doctor 通过：停下汇报并等我决定，不要覆盖冲突文件。

【收尾汇报（然后停下）】
- 改了哪些 architecture 配置、依据是什么；
- validate / generate / doctor 的最终结果；
- 仍存在的风险或未覆盖的语言/动态依赖；
- 最后写一句"可以开始接需求"，然后停下，等我的第一条业务需求；之后按 `.agent/prompts/00-orchestrate.md` 执行。
```

## 使用说明

- **模板目录**：必须是本地可访问的目录（`adopt.sh` 要用）。没有就先 `git clone --depth 1 https://github.com/liuliubiu/ai-dev-governance-template.git <临时目录>`（默认分支即最新版）；`adopt.sh` 默认的 `--repo` / `--ref` 已指向官方仓库与发布 tag，不用填。
- 两阶段之间只有一个停点（第 3 步“确认执行”）；第二阶段自动完成配置、建图与体检，但**不改业务代码**。
- `adopt.sh` 自身是事务式的：预检不通过不写任何文件，执行中途失败按清单回滚。
- 提示词不能替代权限约束：有 shell 权限的 Agent 理论上仍可加 `--force`。要更稳，由你本人核对 dry-run 输出。
- `--mode local` 不会改动已跟踪的 `AGENTS.md`，本机使用时在会话开头让 Agent 先读 `.agent/PROTOCOL.md` 即可。

# AI 规范化开发体系模板（v1.2.0）

这是一个可复制到新项目中的轻量级治理模板。它不绑定某个 AI 编程产品，也不要求目标项目使用某种编程语言。

## 语言约定

- 文档、规则、提示词统一用中文表达，便于团队阅读。
- 标识符保持原样，不翻译：模块 ID、字段名（如 `allowed_dependencies`、`pending_approval`）、文件路径、命令与命令行参数。
- 代码注释与 CLI 输出暂保留英文。原因：测试与脚本按英文串断言，报错串也更好检索。若确实需要，可另行中文化并同步更新测试。

## 设计原则

1. `.agent/PROTOCOL.md` 是跨 Agent 的治理协议正文；仓库根 `AGENTS.md` 只是入口与摘要（各 Agent 会自动读取它），两者不一致时以正文为准。Cursor 用 `.cursor/rules/`、Claude Code 用 `.claude/settings.json` 适配。
2. `architecture/modules.yml` 是模块层级、职责和允许依赖的正式台账。
3. 代码扫描器尝试从实际源代码中提取静态依赖；它不会把无法证明的动态调用关系猜出来。
4. Mermaid 图和 JSON 依赖报告由脚本生成，不应由 Agent 手工随意维护。
5. 开发计划审批凭据与计划文件 SHA-256 绑定。审批后改动计划，凭据自动失效。
6. Git Hooks 是跨 Agent 的本地提交门禁；Claude Hooks 是可选的编辑期门禁。Hooks 不能替代 CI，也不能抵御有意绕过本地检查的行为。

## 目录结构

```text
AGENTS.md                         # 入口与摘要（各 Agent 自动读取）
.agent/PROTOCOL.md                # 治理协议正文（唯一权威来源，不与根目录文件重名）
pyproject.toml                    # 让 src 下的模块可被导入（pip install -e .）
.cursor/rules/                    # Cursor 项目规则适配
.claude/settings.json             # Claude Code 可选 Hooks（编辑期门禁）
.agent/prompts/00-orchestrate.md  # 总入口：一句话触发的完整流程
.agent/prompts/01-discover-and-plan.md
.agent/prompts/02-implement-approved-plan.md
.agent/prompts/03-verify-and-report.md
.agent/plans/active.json          # 当前开发计划
.agent/plans/approval.json        # 人工审批凭据（不要由 Agent 生成）
architecture/project.yml          # 项目与扫描器配置
architecture/modules.yml          # 模块层级、职责、允许依赖
architecture/constraints.yml      # 架构检查规则
architecture/diagrams/            # 自动生成的 Mermaid 图
architecture/generated/           # 自动生成的依赖报告
architecture/decisions/           # ADR 架构决策记录
scripts/install.sh                # 一键环境安装与自检（Unix / Git Bash）
scripts/install.ps1               # 一键环境安装与自检（Windows PowerShell）
scripts/enable-git-hooks.sh       # 启用提交门禁（在基线提交之后）
scripts/enable-git-hooks.ps1
src/core/                         # 示例模块（可被 import core）
src/feature_demo/                 # 示例模块（可被 import feature_demo）
tools/governance/                 # 配置、扫描、图生成和校验核心
tools/architecture/               # CLI 入口
tools/dev/                        # 计划审批、Hooks、提交检查
.githooks/pre-commit              # Git 提交前门禁
tests/                            # 标准库 unittest 测试
```

## 环境要求

- Python 3.10 或更新版本。
- Git。
- 目标项目可以使用任意语言；扫描器当前包含 Python、JavaScript/TypeScript、Java、Go、C/C++ 的基础静态分析适配器，Rust 仅覆盖显式 `mod name;`。C# 仅提供简单 namespace/using 启发式分析。其他语言仍可通过 `code_extensions` 纳入计划范围门禁，但静态依赖会报告为 unsupported。
- Python 依赖仅有 PyYAML。

## 安装

也可以用一键脚本完成"建虚拟环境 + 装依赖 + 生成图表 + 自检测试"：

```bash
sh scripts/install.sh          # macOS / Linux / Windows Git Bash
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install.ps1   # Windows
```

注意：这两个脚本不负责复制模板，也不负责 Git 初始化与启用门禁。确认自检通过后，仍要按下面的步骤完成基线提交，再运行 `scripts/enable-git-hooks.*`。

### Windows PowerShell

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
python -m tools.architecture.generate
python -m tools.architecture.validate
python -m unittest discover -s tests -v
git init
# 先建立初始基线提交，再启用提交门禁：
git add .
git commit -m "chore: bootstrap governance template"
git config core.hooksPath .githooks
```

如果 PowerShell 不允许激活虚拟环境，可以直接执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m tools.architecture.generate
```

### macOS / Linux

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
python -m tools.architecture.generate
python -m tools.architecture.validate
python -m unittest discover -s tests -v
git init
# 先建立初始基线提交，再启用提交门禁：
git add .
git commit -m "chore: bootstrap governance template"
git config core.hooksPath .githooks
chmod +x .githooks/pre-commit
```

如果项目已经有 Git 历史，不要重新 `git init` 或盲目提交所有文件；先审查并提交模板基线，再启用 Hook。

## 第一次使用

### 1. 将模板复制到目标项目

推荐先把模板放入一个独立目录，检查内容后再复制到新项目根目录。不要覆盖目标项目已有的 `AGENTS.md`、`.gitignore`、Git Hooks 或 Agent 配置；应先合并已有设置。

### 2. 配置代码扫描范围

编辑 `architecture/project.yml`：

- `source_roots`：源代码根目录，如 `src`、`app`、`backend`、`packages`。
- `include_dirs`：C/C++ 头文件搜索目录。
- `code_extensions`：项目中所有应纳入改动范围门禁的源代码扩展名，即使扫描器暂不支持该语言也应登记。
- `extensions`：扫描器已有适配器的扩展名映射。
- `go_mod_file`：Go 项目的 go.mod 相对路径。
- `ignore_dirs`：扫描时跳过的目录。

### 3. 登记项目模块

编辑 `architecture/modules.yml`。每个模块至少需要：

- 稳定且唯一的 `id`。
- 项目根目录相对路径 `path`。
- `parent`：父模块 ID；顶层模块填 `null`。
- `responsibility`：模块职责。
- `allowed_dependencies`：允许依赖的其他模块 ID；没有依赖时填 `[]`。

`parent` 是包含关系，`allowed_dependencies` 是依赖约束，两者不等价。

### 4. 生成架构图与扫描报告

```bash
python -m tools.architecture.generate
python -m tools.architecture.validate
```

生成的文件：

- `architecture/diagrams/hierarchy.mmd`：模块父子包含图。
- `architecture/diagrams/dependencies.mmd`：扫描到的实际静态依赖图。
- `architecture/diagrams/allowed-dependencies.mmd`：配置中允许的依赖关系图。
- `architecture/generated/dependency-report.json`：扫描明细、证据文件和支持情况。

图表可以在支持 Mermaid 的 Markdown 预览器中查看。

### 查看生成的图表

`.mmd` 文件只是 Mermaid 源码（纯文本），由 `generate` 写出。**模板不依赖任何渲染器，不需要安装 Node 或 mermaid 包**，`requirements.txt` 里也没有它。要看图，任选一种方式：

- 把内容贴到 Mermaid Live Editor（mermaid.live）直接渲染；
- VS Code 装「Markdown Preview Mermaid Support」扩展，把内容放进 ```` ```mermaid ```` 代码块预览；
- GitHub / GitLab 的 Markdown 原生渲染 ```` ```mermaid ```` 代码块，但**不会**直接渲染 `.mmd` 文件，需要嵌进 `.md`；
- 要导出 SVG / PNG 才需要工具：`npm i -g @mermaid-js/mermaid-cli`，然后 `mmdc -i architecture/diagrams/hierarchy.mmd -o hierarchy.svg`。

`.mmd` 是生成物，不要手改；改完 `modules.yml` 后重新跑 `generate`。

### 5. 建立一个开发计划

```bash
python -m tools.dev.new_plan --id TASK-001 --title "增加数据导入功能" --module core --module feature_demo
```

随后由 Agent 完善 `.agent/plans/active.json` 中的 `summary`、`risks`、`acceptance_criteria`、`allowed_paths` 和 `approved_modules`。此阶段不能修改业务代码。

### 6. 人工审批计划

先审查计划文件，再由用户亲自在终端执行：

```bash
python -m tools.dev.approve_plan
```

输入提示要求的 `APPROVE TASK-001`。脚本会创建 `.agent/plans/approval.json`，其中记录计划文件 SHA-256、审批人和时间。

不要让 Agent 代替用户执行审批，也不要把审批凭据作为普通计划内容交给 Agent 自行修改。

### 7. 开发与提交

Agent 按已批准范围修改代码，更新模块台账（只有架构真的变化时才更新），然后运行：

```bash
python -m tools.architecture.generate
python -m tools.architecture.validate
python -m tools.architecture.generate --check
python -m tools.dev.plan_check --check-scope
python -m unittest discover -s tests -v
```

将变更加入暂存区后提交：

```bash
git add .
git commit -m "feat: add data import"
```

Git Hook 会再次检查架构规则、图表是否同步、代码变更是否在已批准模块内，并运行测试。

任务完成并提交后，由用户归档计划，避免下一项任务覆盖历史审批记录：

```bash
python -m tools.dev.archive_plan
```

## 接入已有项目

### 从 GitHub 拉取后引入（adopt.sh）

模板仓库：`git@github.com:liuliubiu/ai-dev-governance-template.git`，版本用 tag 固定（当前 `v1.2.0`）。在模板仓库里运行：

```sh
# 治理文件进入目标仓库，团队共享（默认）
sh scripts/adopt.sh --target ../your-project --mode shared

# 仅本机使用：写入目标仓库 .git/info/exclude，不改仓库既有文件
sh scripts/adopt.sh --target ../your-project --mode local

# 先预演（只读，不写文件）
sh scripts/adopt.sh --target ../your-project --mode shared --dry-run

# 其他参数：--ref v1.2.0  --repo <SSH/私有地址>  --force 覆盖不同内容
#           --no-merge-agents  --no-hook-chain  --no-hooks
```

行为（**事务式**：预检失败不写任何文件；执行中途失败或被打断，按清单删除本次新增、还原被备份的文件、恢复 exclude 与 `core.hooksPath`）：

- **不覆盖**已存在且内容不同的文件，列为“冲突”；`--force` 才覆盖（覆盖前备份，随事务回滚）。
- **已有 `AGENTS.md`**（shared 模式）：在末尾追加带 `<!-- ai-dev-governance:begin/end -->` 标记的入口块，指向 `.agent/PROTOCOL.md`，原内容一字不动；重复执行不重复追加。`--no-merge-agents` 可关；local 模式不碰已跟踪文件。
- **已有 `.githooks/pre-commit`**（shared 模式）：**链式**保留——原钩子改名为 `pre-commit.repo`，治理钩子会先执行它，再跑治理检查。`--no-hook-chain` 可关；local 模式遇到它会预检失败（不改仓库文件）。
- **自动接线**：结尾执行并回读验证 `git config core.hooksPath .githooks`（`--no-hooks` 可关）；目标不是 git 仓库时跳过并提示。
- **不复制** `README.md`；目标没有 `src/` 时才复制示例模块。
- `--mode local` 把本次**实际新增**的路径写进目标 `.git/info/exclude`。

引入后体检（5 项：hooksPath、钩子版本、PyYAML、validate、生成物一致性）：`python -m tools.dev.doctor`。

| | `--mode shared` | `--mode local` |
|---|---|---|
| 文件是否进目标仓库 | 是，正常提交 | 否，写 `.git/info/exclude` 屏蔽 |
| 团队是否看到 | 看到 | 看不到 |
| 已有 `AGENTS.md` | 追加标记入口块（可关闭） | 不碰，会话开头让 Agent 读 `.agent/PROTOCOL.md` |
| `core.hooksPath` | 自动设置并回读验证（本机生效） | 同样仅本机生效 |
| CI 能否检查 | 能（需另加 workflow） | 不能 |

### 手动方式

下面是不使用脚本时的步骤（与 `adopt.sh` 等价）。

已有仓库不要整目录覆盖，按下面顺序做，每一步都能停下来验证。

1. **只复制治理资产**：`tools/`、`scripts/`、`architecture/`、`.agent/`（含 `PROTOCOL.md` 正文）、`.githooks/`、`AGENTS.md`（作为入口）、`pyproject.toml`。已有 `AGENTS.md` 时不要覆盖，只在末尾追加一段指向 `.agent/PROTOCOL.md` 的说明（`adopt.sh` 会自动追加带标记的块，不用把协议正文塞进 `AGENTS.md`）；`.gitignore` 用追加方式合并（至少补 `.venv/`、`*.egg-info/`）。`README.md` 保留你自己的。
2. **装依赖**：`pip install -r requirements.txt` 和 `pip install -e .`。后一条让 `src` 下的模块可被 `import`，同时把 `pyproject.toml` 的 `name` 改成项目名。非 Python 项目可跳过并删掉 `pyproject.toml`。
3. **改 `architecture/project.yml`**：`source_roots` 填真实源码根目录，`code_extensions` 补齐项目用到的扩展名，`ignore_dirs` 加上构建产物目录。
4. **改 `architecture/modules.yml`**：按真实模块登记 `id` / `path` / `parent` / `responsibility` / `allowed_dependencies`，删掉 `core` 和 `feature_demo` 两个示例，并删掉 `src/core`、`src/feature_demo` 占位目录（`fail_on_missing_module_paths` 会检查目录是否存在）。
5. **第一次跑 `python -m tools.architecture.validate`**，通常会遇到两类报错，处理顺序如下：
   - `Source file is not owned by a registered module`：还有源码目录没登记，补模块或调 `source_roots`。
   - `Undeclared dependency: a -> b`：先打开 `architecture/generated/dependency-report.json` 看实际存在哪些边，**合理的**写进 `allowed_dependencies`，**不合理的**改代码。首次接入可先把 `constraints.yml` 的 `enforce_allowed_dependencies` 设为 `false`，等登记表稳定后再打开。
6. **`python -m tools.architecture.generate`**，确认 `architecture/diagrams/` 与 `generated/` 已更新。
7. **先提交基线，再开门禁**：`git add` → `git commit` → 然后 `git config core.hooksPath .githooks`（`adopt.sh` 会自动执行并回读验证）。仓库原来在 `.githooks/pre-commit` 有自定义钩子时不要覆盖：把原文件改名为 `pre-commit.repo`，治理钩子会自动先执行它（`adopt.sh` 默认就是链式处理）。
8. 仓库原来就有 CI 的话，把 `validate` / `generate --check` / 测试加进已有 workflow（见下文「自动化边界与总入口」）。

## 本机独享：只自己用，不提交到仓库

团队仓库里不想出现这些文件时，用 **`.git/info/exclude`** 排除。它是本机私有文件，不进版本库、不推送、同事看不到；**不要改仓库的 `.gitignore`**，那是受版本控制的，改了对所有人生效。

1. **只复制不会与仓库重名的内容**：`AGENTS.md`（仓库没有时才放）、`architecture/`、`.agent/`、`.cursor/`、`.claude/`、`tools/`、`.githooks/`、`tests/test_governance.py`。
   **不要**复制模板的 `README.md`、`.gitignore`、`src/`、`pyproject.toml`、`requirements.txt`、`scripts/`——它们与真实项目重名，会覆盖或混入已有文件。依赖只需自行安装 `pip install PyYAML`。
2. **追加本机排除规则**：

   ```sh
   cat >> .git/info/exclude <<'EOF'
   # --- AI 治理模板：仅本机使用，不提交 ---
   /AGENTS.md
   /architecture/
   /.agent/
   /.cursor/
   /.claude/
   /tools/
   /.githooks/
   /tests/test_governance.py
   /.venv/
   EOF
   ```

   PowerShell：

   ```powershell
   @'
   # --- AI 治理模板：仅本机使用，不提交 ---
   /AGENTS.md
   /architecture/
   /.agent/
   /.cursor/
   /.claude/
   /tools/
   /.githooks/
   /tests/test_governance.py
   /.venv/
   '@ | Add-Content .git\info\exclude -Encoding UTF8
   ```

3. `git config core.hooksPath .githooks` 只写本机 `.git/config`，不会传给同事。
4. **验证**：`git status --short` 应为空；`git add -A` 后再看仍为空；同事 clone 下来只有原项目文件、`core.hooksPath` 为空。
5. 模板里的 `architecture/modules.yml` 要改成真实模块（`path` 指向仓库真实目录、`source_roots` 指向真实源码根），它只是你的本机视图，同事看不到。

注意事项：

- `git clean -fdX` 会把这些被忽略的目录连同 `.venv` 一起删掉，不要随手执行。
- 换机器或重新 clone 后，模板文件与 `core.hooksPath` 都要重新放置。
- 仓库已有受版本控制的 `AGENTS.md` / `.cursor/rules/` 时，无法用忽略覆盖已跟踪文件。做法是保留仓库版本不动，把本机治理协议另存为单独文件并让入口提示词指向它；或者与团队合并成一份（那就会进仓库）。
- 这种模式下 CI 看不到任何治理检查，只有你本机的 pre-commit 生效。

## 自动化边界与总入口

把 `.agent/prompts/00-orchestrate.md` 当作一次会话的入口提示词（或做成所用工具的自定义命令 / Skill），即可从一句业务需求走到可提交状态，中途只需三次确认。

| 环节 | 能否自动 | 由谁执行 |
|---|---|---|
| 只读勘察、填写计划 | 可自动 | Agent |
| 审批计划 | 必须人工 | 用户本人在终端确认 |
| 按范围实施 | 可自动 | Agent |
| 生成图表、校验、跑测试 | 可自动 | Agent |
| 提交 | 可自动，建议人工确认一次 | Agent 执行，Git Hook 复核 |
| 归档 | 必须人工 | 用户本人 |

不同工具的强制力不一样：只有 Claude Code 通过 `.claude/settings.json` 接了编辑期门禁（`approval_gate`）；Cursor 只有规则；Codex、WorkBuddy、DeepSeek 等工具一般只读取 `AGENTS.md`。在没有编辑期门禁的工具里，Agent 必须在每批改动后自行运行 `python -m tools.dev.plan_check --check-scope`，这是唯一的过程防线。跨所有工具都生效的硬门禁只有 `.githooks/pre-commit`。

`approve_plan` 与 `archive_plan` 从标准输入读取确认词，因此**用管道同样能喂入**（例如 `echo 'APPROVE TASK-001' | python -m tools.dev.approve_plan`）。"只有用户能审批"目前依赖授权约定，不是技术强制；若要变成硬约束，可在脚本中校验 `sys.stdin.isatty()`。

## 常用命令

| 命令 | 作用 |
|---|---|
| `python -m tools.architecture.scan` | 扫描代码并输出依赖 JSON |
| `python -m tools.architecture.generate` | 更新 JSON 报告与 Mermaid 图 |
| `python -m tools.architecture.generate --check` | 只检查生成文件是否过期，不写文件 |
| `python -m tools.architecture.validate` | 检查模块定义、依赖约束和循环依赖 |
| `python -m tools.dev.new_plan ...` | 创建新的待审批计划 |
| `python -m tools.dev.approve_plan` | 由用户在终端确认计划 |
| `python -m tools.dev.archive_plan` | 任务完成后由用户确认归档，并清空当前计划 |
| `python -m tools.dev.plan_check` | 检查审批凭据有效性 |
| `python -m tools.dev.plan_check --check-scope` | 检查当前 Git 暂存区是否超出批准范围 |
| `python -m tools.dev.change_report` | 输出当前工作区变更报告 |
| `python -m unittest discover -s tests -v` | 运行模板自测 |
| `python -m tools.dev.doctor` | 体检：hooksPath、钩子版本、PyYAML、validate、生成物一致性 |

## 当前静态扫描器支持范围与限制

| 语言 | 当前处理方式 | 主要限制 |
|---|---|---|
| Python | AST 解析 import/from import | 动态导入、运行时修改 sys.path、复杂 namespace package 不保证完整 |
| JavaScript / TypeScript | 解析 import/export/require/dynamic import 的相对路径 | tsconfig paths、bundler aliases、条件导出需要扩展配置 |
| Java | 解析 import 并按包路径映射源码目录 | 多模块 Maven/Gradle、生成源码和复杂 module-path 需适配 |
| Go | 读取 go.mod module path 和 import | replace、本地 workspace、多模块 go.work 需要扩展 |
| C / C++ | 解析双引号 include 并查找 include_dirs | 宏条件编译、生成头文件、编译器真实 include 路径不完全可知 |
| C# | 尝试按 namespace 路径解析 using | namespace 与目录不一致、global using、别名、项目引用需扩展 |
| 其他语言 | 记录 unsupported extension | 不会推断依赖；需新增 Adapter |

静态依赖不是运行时调用图。反射、依赖注入、插件注册、RPC、数据库访问、消息队列和动态加载等关系，应通过显式接口元数据、运行时追踪或人工架构记录补齐。

## 对 Agent 的重要说明

- `.agent/PROTOCOL.md` 是规则正文（唯一权威来源）；根 `AGENTS.md` 是入口，`.cursor/rules/` 与 `.claude/settings.json` 只做适配，不维护第二套冲突规范。
- `approval.json` 是用户审批凭据，Agent 不得创建、编辑或删除。
- 任务完成并提交后，由用户运行 `python -m tools.dev.archive_plan` 归档当前计划，之后再创建下一项任务。
- 若需求超出批准模块，先停下来更新计划并重新审批。
- `generate.py` 只生成图和扫描报告；它不会自动修改 `modules.yml` 以“吞掉”违规依赖。
- 发现违规依赖时，先检查代码设计；确实需要架构变更时，先修改计划并取得重新审批。
- 不得声称扫描覆盖了不支持的语言或动态依赖。

## 扩展新语言

在 `tools/governance/scanner.py` 中新增适配逻辑，或将其拆为 `tools/governance/adapters/<language>.py`。适配器输出统一边结构：

```json
{
  "from": "module_id",
  "to": "module_id",
  "kind": "static-import",
  "evidence": {"file": "src/a/file.ext", "line": 12, "specifier": "..."}
}
```

为适配器增加测试，再将语言扩展名登记到 `architecture/project.yml`。

## 安全说明

Git Hooks 和 Agent Hooks 会在本机执行命令。阅读并理解脚本后再启用。提交前检查可被 `git -c core.hooksPath=/dev/null commit` 或 `--no-verify` 绕过，所以受保护分支还应在 CI 中重复运行校验命令。

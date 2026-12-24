# AI 规范化开发体系模板 v2.2.0

这是一个可接入新旧项目的轻量级治理模板。它不绑定某个 AI 编程产品，也不要求目标项目使用某种编程语言。

## 先看项目能做什么

用浏览器打开本地的 [项目地图](architecture/diagrams/features.html)，在顶部切换 **功能地图** 和 **项目架构**。网页包含全部图形和数据，离线可用。这里展示模板自身，接入其他项目时按 [接入指南](.agent/prompts/04-adopt-into-project.md) 重新取证。

日常只需把需求交给 Agent，要求遵循 [统一流程](.agent/prompts/00-orchestrate.md)。第一次确认改什么。第二次看报告、亲自操作，在项目终端选择交付方式。最终确认会直接执行，无需再发消息。部署另行审批。

### 地图怎么读

| 想知道什么 | 去哪里看 | 怎么读 |
|---|---|---|
| 项目能做什么 | 功能地图 → 综合 | 一个框是一项功能。模板上排三项串起一次开发，下排是查阅工具和项目接入。 |
| 谁先做、失败怎么办 | 双击功能 → 流程 | 顺着浅蓝实线读。橙色虚线按所标条件退回。点步骤查看与其他功能如何交接。 |
| 执行时用到了谁 | 依赖 | 紫色虚线指向用到的程序或数据。点线看具体调用方、作用对象和依据。 |
| 怎么安装、如何验证 | 双击功能 → 测试与部署 | 绿色虚线指向安装、启动或检查的对象。 |
| 在哪段代码 | 双击功能 → 代码 | 按职责查文件、行号、函数和共用者。没有行号时只定位到文件。 |
| 项目用了哪些技术 | 项目架构 | 按界面、开发、数据、测试、部署、维护汇总。虚线标明具体动作。点框查证据和对应功能。待盘点表示缺少记录。 |

例如，审批时读取 `active.json`，核验时再次读取该文件和 `approval.json`。读文件不会重新执行创建计划的步骤。打开已有网页可以随时查阅，只有生成地图时才会运行扫描器。两个框并排或没有连线，都不能据此判断能否并行或独立运行。

滚轮缩放，拖动画布平移，双击空白或按 `F` 适应画布。按 `/` 搜索功能、文件、函数或技术，按 `Esc` 关闭详情或返回。收起的目录可从左上角打开。右上角“读图说明”可随时查阅。

技术模块的包含、静态导入和允许依赖仍分别见原三张图。页面源码位于 [architecture/views](architecture/views)，修改源码或清单后用 `python -m tools.architecture.generate` 重新生成，勿直接编辑生成的 HTML。

## 语言约定

- 文档、规则、提示词统一用中文表达，便于团队阅读。
- 标识符保持原样，不翻译：模块 ID、字段名（如 `allowed_dependencies`、`pending_approval`）、文件路径、命令与命令行参数。
- 用户地图和影响报告使用中文，底层校验命令保留英文诊断。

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
architecture/features.yml         # 跨目录的功能、部件、代码标记与关系证据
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
.githooks/pre-commit              # 提交检查
.githooks/pre-push                # 逐项核对推送目标
.agent/reports/                   # 本机任务图、报告和计时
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
python -m tools.dev.doctor --enable-hooks
python -m tools.dev.doctor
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
python -m tools.dev.doctor --enable-hooks
python -m tools.dev.doctor
```

如果项目已经有 Git 历史，不要重新 `git init` 或盲目提交所有文件；先审查并提交模板基线，再启用 Hook。

## 第一次使用

### 1. 让 Agent 识别项目状态

把下面这段发给 Agent，替换模板路径和目标路径。使用可信的完整模板仓库，Windows 可通过 Git Bash 执行 sh 命令。

> 请按 <模板目录>/.agent/prompts/04-adopt-into-project.md，将治理模板接入 <项目目录>。自动识别新项目、已有项目和旧版本，保留项目配置、功能地图、审批历史和原钩子。先给我看预演和冲突，再按目标项目的审批流程实施。完成后展示地图、版本及两道 Git 钩子的实际体检结果。

普通项目请通过接入脚本安装。直接复制整仓会带入模板专用发版标记和历史。首次安装见下文接入指南。仅希望在本机使用时说明 local 模式。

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

### 4. 生成功能地图与扫描报告

按 [清单字段和示例](.agent/prompts/04-adopt-into-project.md) 登记 `architecture/features.yml`。可跨语言和目录登记，分组、功能、实现位置逐层展开。模板自身有六个功能。旧项目不提供清单时，继续生成原有三图与依赖报告。首次生成后将功能索引连同清单一并纳入版本管理，后续才能追踪删除前的位置。

```bash
python -m tools.architecture.generate
python -m tools.architecture.validate
```

建图后可用的文件包括

- `architecture/diagrams/features.html` 离线功能地图，无需服务器或 Mermaid 插件。
- `architecture/diagrams/features.mmd` 按功能分组的步骤图，技术依赖请看离线页面。
- `architecture/generated/features.json` 代码位置和未归类文件。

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
python -m tools.dev.new_plan --id TASK-001 --title "增加数据导入功能" --module core --module feature_demo --tier T2
```

也可用 `python -m tools.dev.new_plan --id TASK-002 --title "更新验收说明" --no-source --feature delivery`。按 [计划清单](.agent/prompts/01-discover-and-plan.md) 补全。预计文件用于核对，允许路径限制范围。每批修改都要检查新增、未暂存和已暂存内容。

### 6. 在项目窗口中确认

Agent 执行下列入口，Windows 会打开位于这个工作树根目录的独立控制台。用户只需对照任务、分支、影响图和范围，输入确认词，其他输入取消。macOS 使用 Terminal，Linux 尝试 x-terminal-emulator。无桌面或启动失败时由本人在项目根目录手动执行右列命令。加 `--preview` 可只查看启动参数。

| 时机 | Agent 打开窗口 | 无窗口时本人运行 |
|---|---|---|
| 开始开发 | `python -m tools.dev.terminal plan` | `python -m tools.dev.approve_plan` |
| 试用后验收 | `python -m tools.dev.terminal accept` | `python -m tools.dev.accept_changes` |
| 提交后另准推送 | `python -m tools.dev.terminal push origin refs/heads/main` | `python -m tools.dev.authorize_push origin refs/heads/main` |
| 继续未完成的交付 | `python -m tools.dev.terminal resume` | `python -m tools.dev.delivery` |
| 手动归档 | `python -m tools.dev.terminal archive` | `python -m tools.dev.archive_plan` |

替换示例远端和目标。打开窗口不产生许可。计划审批绑定原始字节、仓库、工作树和分支。旧计划保留原校验，使用新版工具新签的凭据均检查工作树。审批历史、本机报告和 Git 目录内的授权文件不共享。

### 7. 先看预计，再对照实际

```sh
python -m tools.dev.context 查询词 --limit 6
python -m tools.dev.change_report --planned --html --brief
# 本人批准并完成开发后
python -m tools.architecture.generate
python -m tools.dev.plan_check --check-scope
python -m tools.dev.verify
python -m tools.dev.change_report --html --brief
```

打开 `.agent/reports/<任务号>/planned-impact.html` 或 `impact-diff.html`。后一页可切换计划、实际、对照，按“仅实改”过滤。点击功能看文件、行号和修改前位置。右上角可看完整报告。原入口 `architecture/diagrams/changes.html` 也会刷新。交付报告可反复加 `--test-result "命令及实测结果"`。计划页独立保存当时的地图，交付页在当前结构上标记原计划。

蓝色表示预计，绿色表示实际或如期，红色表示计划外命中，灰色表示预计未动，橙色表示可能波及，紫色表示待核实。一个功能可同时需核实和可能波及，详情保留两项。未预期和越界分别按 expected_files 与 allowed_paths 核对。差异以 HEAD 和工作区为准，暂存后确认没有残留编辑。旧索引追踪删除和移动前的位置，local 模式在计划阶段保存本机快照。无清单时按模块和文件核对。共享文件只凭文件名不判定功能变动。范围不清时查看 impact-diff.json 的 gaps，结合代码验证。

#### 测试成本

审批等级 L1–L3 和验证等级 T1–T3 独立。先审核 [项目配置](architecture/verification.yml) 中的本地命令，再执行。分级仅控制自动测试，人工试用、架构校验和权限核对仍需执行。

| 等级 | 适用 | 自动选择 |
|---|---|---|
| T1 | 样式、文案 | 治理基础测试、匹配的轻量命令 |
| T2 | 局部行为 | 再加入匹配的业务与集成测试 |
| T3 | 权限、迁移、核心流程 | 不按范围筛掉检查，运行完整 unittest 和配置的回归 |

配置中的 files 和 features 任一命中即可。缺失清单时保守运行功能检查。工具、钩子、迁移和 full_on 路径自动加严。旧计划默认 T3。无配置时保留完整 unittest，需要另列目标项目的真实检查。用 `--tier T3` 临时加严，不能下调计划等级。

`verification.json` 和 `timing.json` 记录选择原因、环境与秒数。默认只显示摘要，排错可加 `--verbose` 在本机查看最后一段输出。可在干净基线上明确执行 `python -m tools.dev.verify --record-baseline` 记录失败。对比命令、环境、退出码与输出特征，已知失败仍会阻止提交。环境异常先排除，修复后重新验证。

缓存仅适用于显式启用且输入明确的成功测试，最长一小时。指纹包含工作树、HEAD、计划、等级、工具环境、命令、配置、Git 可见文件内容和声明的额外文件与环境变量。外部数据库、网络、依赖环境难以穷举时关闭复用或用 `--fresh` 重跑。脚本本地计算不调用模型。Agent 优先查看摘要和相关证据，避免反复读取整页 HTML 和测试日志。

### 8. 验收、提交和推送

只暂存已审阅的本次内容。执行 `python -m tools.dev.plan_check --check-scope --staged` 并展示 `git diff --cached --stat`。用户无关改动应隔离。已提交计划的原样归档副本可留在暂存区以外。

打开验收窗口后，先看提交说明、项目、分支和默认上游。以本模板为例，origin 是远端名，main 是分支。两者都可从跟踪关系读取。没有明确上游时会要求填写。

| 选择 | 最终确认后的结果 |
|---|---|
| 1 | 仅本地提交，不创建标签 |
| 2 | 提交并推送到展示的上游，模板自身同时发布新版本标签 |
| 3 | 自行指定远端与分支，核实后提交并推送 |
| 其他 | 取消本次操作 |

按需输入 y 开启成功后归档，回车保留计划。**输入 `ACCEPT 任务编号` 会立即执行所选操作。** 窗口独立运行，不需要再唤醒 Agent。提交时 Git 钩子运行一次验证，可能耗时数分钟，请等到看到结果。验收前的测试报告和提交时的检查是两个阶段。输入或环境变化时会重新运行测试。

仅提交后可另行打开推送窗口，确认后也会直接推送。授权绑定工作树、分支、提交、远端名、推送地址和完整引用。禁止附带其他标签、删除、覆盖或非快进更新。存在多个推送地址或读写地址不同时停止，须先核实仓库设置。

**模板自身发版** 由 `.agent/release.yml` 启用。每次更新先在计划里定版本，修改 VERSION、tools/dev/__init__.py、pyproject.toml、scripts/adopt.sh 中的 REF、README 和 CHANGELOG。版本采用递增的 X.Y.Z。交付脚本从 Git 树读取版本，创建 vX.Y.Z 附注标签并将其与分支原子推送，核对远端分支和标签对应的提交。普通项目不继承这项规则。标签可能触发已有流水线，模板不会创建 GitHub Release 或执行部署。

**如果中断**，提交前失败时保留暂存内容，解决问题后重新验收。已提交但推送或归档未完成时保留本地提交和已创建的标签。运行 `python -m tools.dev.terminal resume`，核对目标并输入提示中的恢复词。恢复不会再次提交。远端拒绝原子更新时不拆成两次推送。提交、标签或目标变动时停止并人工核对。只在所选步骤全部完成且本人同意时归档。归档会在工作区保留历史计划并重置当前任务。

## 接入已有项目

### 使用本地模板接入

默认使用脚本所在模板。接入 Git 项目前应已有初始提交。空仓库先经本人同意建立初始基线，或用 --no-hooks 分步接入。显式指定 `--ref` 时会拉取对应远端版本，旧版可能没有新功能。请先预演，确认冲突和目标后再安装。

```sh
# 治理文件进入目标仓库，团队共享（默认）
sh scripts/adopt.sh --target ../your-project --mode shared

# 仅本机使用：写入目标仓库 .git/info/exclude，不改仓库既有文件
sh scripts/adopt.sh --target ../your-project --mode local

# 先预演（只读，不写文件）
sh scripts/adopt.sh --target ../your-project --mode shared --dry-run

# 其他参数：--ref v2.2.0  --repo <SSH/私有地址>  --force 覆盖不同内容
#           --no-merge-agents  --no-hook-chain  --no-hooks
```

行为（**事务式**：预检失败不写任何文件；执行中途失败或被打断，按清单删除本次新增、还原被备份的文件、恢复 exclude 与 `core.hooksPath`）：

- **不覆盖**已存在且内容不同的文件，列为“冲突”；`--force` 才覆盖（覆盖前备份，随事务回滚）。
- **已有 `AGENTS.md`**（shared 模式）：在末尾追加带 `<!-- ai-dev-governance:begin/end -->` 标记的入口块，指向 `.agent/PROTOCOL.md`，原内容一字不动；重复执行不重复追加。`--no-merge-agents` 可关；local 模式不碰已跟踪文件。
- **已有 pre-commit 或 pre-push**（shared 模式）：**链式**保留——原钩子加 .repo 后缀保留。提交先查原钩子，推送先核对许可，传给原钩子同一份更新列表。`--no-hook-chain` 可关；local 模式遇到它会预检失败（不改仓库文件）。
- **自动接线**：结尾执行并回读验证 `git config core.hooksPath .githooks`（`--no-hooks` 可关）；目标不是 git 仓库时跳过并提示。
- **不复制** `README.md`、`.agent/release.yml`、模板功能清单、生成图、活动任务和审批记录；目标没有 `src/` 时才复制示例模块。
- `--mode local` 把本次**实际新增**的路径写进目标 `.git/info/exclude`。

按 04 建图后在每棵工作树体检，检查版本、双钩子、Python 环境和架构。运行 `python -m tools.dev.doctor`。

| | `--mode shared` | `--mode local` |
|---|---|---|
| 文件是否进目标仓库 | 是，正常提交 | 否，写 `.git/info/exclude` 屏蔽 |
| 团队是否看到 | 看到 | 看不到 |
| 已有 `AGENTS.md` | 追加标记入口块（可关闭） | 不碰，会话开头让 Agent 读 `.agent/PROTOCOL.md` |
| `core.hooksPath` | 自动设置并回读验证（本机生效） | 同样仅本机生效 |
| CI 能否检查 | 能（需另加 workflow） | 不能 |

### 升级已有项目

在带旧发行标签的完整模板仓库中运行。下例沿用 shared 模式，原项目是 local 则改为 local。

```sh
sh scripts/adopt.sh --target ../your-project --mode shared --upgrade --dry-run
# 预演和目标项目审批通过后
sh scripts/adopt.sh --target ../your-project --mode shared --upgrade
```

脚本读取目标工具版本。无标识的旧版需先查明原始版本，两个命令都补上 `--from-ref vX.Y.Z`。与旧标签一致的工具可更新，Windows 换行差异会被忽略。项目配置原样保留，工具存在本地定制时整批停止，由 Agent 比对旧版、项目版和新版逐项合并。升级不会自动删除旧文件。不要用 --force 绕开冲突。

用 `git worktree list` 逐树盘点。Git 配置和 info/exclude 可能共享，但本地工具和授权不会同步。已有自定义 hooksPath 或默认钩子请先手动合并。保留现有架构配置、打包配置、忽略规则和适配文件，切勿盲用 --force。先在独立分支审查预演结果，保留原有 AGENTS、项目台账、钩子和审批历史。手动合并冲突并升级配套工具与测试，避免不同版本混用。已有任务可按原版本完结归档，或保留原计划与凭据，在新版下另做成果验收。不要修改已批准计划。旧版本已跟踪的审批凭据需要由用户先处理。确认 Git 忽略以下文件。

```gitignore
.agent/plans/**/approval.json
/architecture/diagrams/changes.html
/.agent/reports/
__pycache__/
```

治理工具仍需 Python 和 PyYAML。目标项目可以使用其他语言。按 04 在目标项目生成视图，重新运行测试和体检。如需回退，恢复升级前的工具、钩子和架构配置，再从原台账生成图表。local 模式仅在本机使用，CI 看不到本地文件，删除被忽略文件会丢失本机配置。

不同 Agent 统一读取协议，Claude Code 可在编辑期调用检查。其他工具每批运行范围检查。Git 钩子需在每个克隆启用。本地脚本不能认证操作者身份，分支保护和发布权限需由托管平台保证。

## 常用命令

| 命令 | 作用 |
|---|---|
| `python -m tools.architecture.scan` | 扫描代码并输出依赖 JSON |
| `python -m tools.architecture.generate` | 更新 JSON 报告与 Mermaid 图 |
| `python -m tools.architecture.generate --check` | 只检查生成文件是否过期，不写文件 |
| `python -m tools.architecture.validate` | 检查模块定义、依赖约束和循环依赖 |
| `python -m tools.dev.new_plan ...` | 创建新的待审批计划 |
| `python -m tools.dev.approve_plan` | 由用户在终端确认计划 |
| `python -m tools.dev.accept_changes` | 本人确认后执行所选交付 |
| `python -m tools.dev.archive_plan` | 任务完成后由用户确认归档，并清空当前计划 |
| `python -m tools.dev.plan_check` | 检查审批凭据有效性 |
| `python -m tools.dev.plan_check --check-scope` | 检查工作区与暂存区，追加 --staged 只查暂存 |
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
- 任务交付后，如未自动归档，由用户运行 `python -m tools.dev.archive_plan` 归档当前计划，之后再创建下一项任务。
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

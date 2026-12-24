# 只读勘察与计划

按正文只读勘察，用 `python -m tools.dev.context 路径或关键词` 定位证据。检查工作区已有修改，记录与本任务无关的内容，不覆盖、不混入。

从“谁想完成什么”描述需求。按功能图追踪入口、界面或命令、处理逻辑、数据读写、外部接口、运行配置、部署和测试。核实关键文件与代码段。区分包含、允许依赖、扫描证据和推测。列出直接修改、可能波及、明确不动和仍需确认的部分。

新建计划时重复使用 `--module`、`--feature`；不改受管源码时用 `--no-source`。另选 `--tier T1|T2|T3` 并说明理由。已有活动任务不得覆盖。补齐以下字段。

- `summary` 用用户看得懂的话说怎么改。`approved_modules` 只写拟改技术模块。
- `expected_features` 列功能 ID，`expected_files` 列预计文件或模式。没有清单时说明依据与限制。`downstream_impact` 逐条写出间接影响和原因。
- `allowed_paths` 只保留计划、确实会变的生成物和拟改路径。测试、配置和脚本也要逐项考虑。预计清单用于对照，允许范围控制编辑。
- `expected_dependency_changes`、`expected_interface_changes`、`risks`、`non_goals`、`acceptance_criteria` 和 `manual_checks` 写明依赖、契约、风险、非目标、测试命令、用户操作和预期结果。L3 补迁移与回滚。

按正文展示计划图、范围、间接影响和体验预期，打开审批窗口后等待。

模板仓库有 .agent/release.yml。每次模板更新都在计划中明确新版本，列入 VERSION、tools/dev/__init__.py、pyproject.toml、scripts/adopt.sh、README.md 和 CHANGELOG.md。普通接入项目按自身版本策略处理。

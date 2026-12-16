# 校验与汇报

执行一次校验，不要扩大范围，也不要顺手开始另一个任务。

1. 把完整 diff 与已批准的计划对照审阅。
2. 运行 `python -m tools.architecture.validate`。
3. 运行 `python -m tools.architecture.generate --check`。
4. 运行 `python -m tools.dev.plan_check --check-scope`。
5. 运行相关的单元/集成测试，并报告准确的命令与结果。
6. 确认生成的图表与依赖报告是最新的。
7. 汇报：新增/修改/删除的模块；改动的文件；实际的静态依赖变化；接口变化；更新过的图表；测试结果；与计划的偏差；不支持语言与运行时分析的局限；遗留风险。
8. 对跳过或失败的检查，不得声称成功。

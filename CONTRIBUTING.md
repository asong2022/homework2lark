# 贡献指南

感谢参与 `shi-homework2lark`。

## 开发原则

- 教师确认后的非空修订是题目进入复用流程的质量门；产品不维护另一套待审核/已审核状态。
- 原始数据、机器结果和人工修订必须分层保存，禁止覆盖上游证据。
- 题目资产与学生错误事件分开建模。
- 不为未来能力提前引入微服务、队列、向量数据库或学生账号系统。
- 新增外部 Provider 时，业务层只能依赖统一接口。

项目约束位于 `.trellis/spec/`。修改跨层字段或流程前，请同时检查 API、OpenAPI、Skill 客户端、持久化映射和测试。当前决策见 ADR 中标记为 Accepted 的条目；Superseded 条目和历史 Proposal 不构成现行执行指令。

## 隐私门槛

提交中禁止包含：

- 真实学生姓名、学号、作业、试卷或批改痕迹；
- `.env`、API Key、Token、Base ID 或附件下载地址；
- 数据库、运行日志、OCR 原始证据和本机绝对路径；
- 未获授权的教材或试卷扫描件。

示例必须使用合成数据。发现凭据误提交时，先撤销凭据，再处理 Git 历史。

## 本地检查

```powershell
uv sync --directory apps/api --group dev --extra documents --inexact
uv run --inexact --directory apps/api pytest
uv run --inexact --directory apps/api ruff check .
uv run --inexact --directory apps/api ruff format --check .
uv run --inexact --directory apps/api mypy src
uv run --inexact --directory apps/api --extra documents python -m unittest discover -s ../../.agents/skills/shi-homework2lark/tests -p "test_*.py"
uv run --inexact --directory apps/api python ../../.agents/skills/shi-homework2lark/scripts/package_bundle.py verify --package ../../artifacts/skills/shi-homework2lark.skill
```

仓库没有浏览器工作台或 JavaScript workspace。运行时变更使用隔离的数据库/API 启动集成测试；Windows 启动器还需在 Windows PowerShell 下验证。开发者要前台热重载时显式使用 `scripts/start-local.ps1 -Mode api`，教师默认启动复用隐藏的托管服务。

## 架构退役必须闭环

新路径可用不代表旧路径已退役。替代一个能力时，同时处理调用方、命令帮助、无消费者的实现和当前文档；没有数据消费者的动作从 CLI 删除，在参数解析阶段拒绝。不要留下只会报错却仍被当作正常能力列出的命令，或用恒零字段假装仍能提供统计。

旧数据库迁移、已打印练习的 manifest、反馈事件和仍被教师 Base 使用的格式属于数据兼容，不随旧命令一起删除。测试夹具由测试目录持有，不为旧测试在生产类上保留字段定义。

## Pull Request

PR 应说明：

- 改了什么、为什么改；
- 对教师流程和数据模型的影响；
- 失败时保留哪些证据、如何重试；
- 完成了哪些自动化测试；
- 是否引入第三方数据传输或新增环境变量。

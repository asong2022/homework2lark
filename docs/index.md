# 文档索引

当前架构决策以 [ADR](./architecture-decision-record.md) 中的 Accepted 条目为准；具体命令、字段和错误行为由 `.trellis/spec/` 与代码测试维护，HTTP 字段以生成的 OpenAPI 为准。下列 Proposal 记录当时的问题与取舍，必须先读其状态，不能把历史建议当成待执行的当前需求。

## Phase 1 产品与架构

- [Bootstrap 假设](./bootstrap-assumptions.md)
- [Phase 1 PRD](./phase-one-prd.md)
- [领域模型](./domain-model.md)
- [数据流](./data-flow.md)
- [OCR Provider 抽象](./provider-abstraction.md)
- [Normalized Problem Record](./normalized-problem-record.md)
- [API Contract](./api-contract.md)
- [验收标准](./acceptance-criteria.md)
- [Architecture Decision Record](./architecture-decision-record.md)
- [Roadmap](./roadmap.md)
- [Bootstrap Summary](./bootstrap-summary.md)

## 历史提案与采纳结果

- [自动框题、多 OCR 与飞书多维表格](./proposals/intake-multi-ocr-lark-expansion.md)
- [学生错题分组与个人错题集](./proposals/student-mistake-occurrence-expansion.md)
- [学生个人精准练习](./proposals/student-personal-precision-practice.md)
- [班级批量个人练习与分批录入](./proposals/class-batch-practice-and-staged-intake.md)
- [收集方式与再练回收](./proposals/fully-automated-skill-intake-and-retry.md)

## Trellis

编码与审查规则位于 `.trellis/spec/`。产品当前采用 Agent 单入口，任务工件不进入公开发布仓库。

# Project Bootstrap Contract

## Adopted Trellis Level

- Profile: `llm-app`
- Preset: `standard`
- Adoption: L1 project specs plus L2 task planning
- Product phase: Phase 1 / MVP

## Pre-Development Checklist

1. Read `docs/bootstrap-assumptions.md`.
2. Read the active task artifacts.
3. Confirm the change stays inside one of the current capabilities, including `problem-asset-publication` and Base-only `agent-assisted-student-mistake-groups`.
4. Read the backend index and the product Skill contract for every touched application or command.
5. If scope crosses a boundary in [Capability Boundaries](./capability-boundaries.md), stop implementation and write a proposal.
6. For the current cross-layer contract, read [Phase 1 Vertical Contract](./phase-one-vertical-contract.md).
7. When changing local startup commands or Windows launch behavior, read [Local Development Launcher](./local-development-launcher.md).
8. When changing Agent manual boxes, automatic candidates or batch region confirmation, read [Automatic Region Selection Contract](./automatic-region-selection-contract.md).
9. When publishing teacher-confirmed problem assets, read `../backend/publication-guidelines.md`.
10. When changing Agent-assisted intake, manual framing, Base publication, variant generation, writeback, teacher confirmation, or assembly reads, read [shi-homework2lark Contract](./shi-homework2lark-contract.md).
11. When changing multi-format Agent intake, complete-question boundaries, variant diagrams, Word assembly, or retry feedback, also read the matching references under `.agents/skills/shi-homework2lark/references/` and keep `wumu-jihe-html` as a separate reusable diagram skill.
12. For runtime readiness, optional OCR, teacher-edit protection, private retry evidence or canonical releases, read [Reliability and Learning Loop](./reliability-learning-loop-contract.md).

## Quality Check

- The shared flow is material normalization → complete-question selection → AI vision / teacher text / optional OCR → current immutable revision → explicit Base publication → linked variant catalog → immutable practice manifest + Word → private retry evidence → next selection/variation. Manual framing stays in the conversation; chat may use Yescan group-level candidates; Quark wrongbook keeps its baseline/new-only contract.
- In identified mode, only exact private-roster names appear in teacher-confirmed `错题记录.对应学生`; options follow private student-number order, while numbers remain outside Base and duplicate names stop the workflow. No student table/account, class relation/analytics, backend generation, queue, FastAPI PDF pipeline, multi-provider routing, or authorization platform was added.
- Architecture and product docs remain consistent with task contracts and executable tests.
- Keep `manual + frame` alongside `chat` and `single`; the optional 1–20-image batch wrapper covers only `chat/single`, saves per-item progress and never makes detection mandatory. Table fidelity and optional worksheet image scale follow Scenario H of the Skill contract.
- Local launcher changes preserve existing `.env`, SQLite data, uploaded files and fixed ports. The OCR default remains hosted `PaddleOCR-VL-1.6`; missing credentials must be explained, never replaced with fabricated OCR output.
- Replacements must retire unused commands/helpers and current instructions together; historical data compatibility is a separate responsibility. Follow the retirement scenario in the reliability contract, not an old Proposal as a second active workflow.

# Current Active Task

## Task Metadata
- **Task ID**: `HW-DATA-01`
- **Backlog Source**: `docs/backlog/homework-backlog.md`
- **Branch**: `homework_agent_branch`
- **Phase**: `HW FASE 1: Base Curricular Multi-Nivel y Panel Semanal Docente`
- **Title**: TAREA 1.2. Contrato JSON Curricular y Seed Idempotente de GET 3
- **Current State**: `WAITING_HUMAN_APPROVAL`
- **Assigned Agent**: `Planner` (awaiting human review of `task_spec.md`)
- **Iteration / Retry Count**: `0 / 3`
- **Dependencies**: `HW-BE-01` (`COMPLETED`)

## Progress Tracking
- [x] Planning (`Planner`) $\rightarrow$ `tasks/HW-DATA-01/task_spec.md` *(awaiting approval)*
- [ ] Implementation (`Implementer`) $\rightarrow$ `tasks/HW-DATA-01/implementation_report.md`
- [ ] Verification (`Tester`) $\rightarrow$ `tasks/HW-DATA-01/test_report.md`
- [ ] Documentation (`Documenter`) $\rightarrow$ `tasks/HW-DATA-01/documentation_report.md`
- [ ] Version Control (`Committer`) $\rightarrow$ `tasks/HW-DATA-01/commit_report.md`

## Active Artifacts
- **Backlog Specification**: `docs/backlog/homework-backlog.md`
- **Task Spec**: `tasks/HW-DATA-01/task_spec.md` (and `tasks/HW-DATA-01/task_spec.json`)

## Context & Execution Notes
`HW-BE-01` committed cleanly (`bd26ea3`, `9cc3a42`).
Planner authored `tasks/HW-DATA-01/task_spec.md` defining `CurriculumSeedSchema`, `backend/app/homework/seeds/get3_curriculum.json` (GET 3 Term 1: `U1, U5, U2, U4` + `BM1–BM4`), and idempotent CLI `python -m app.homework.seeds.loader --file <ruta.json>`.
Awaiting human confirmation (especially whether to use the structured Cambridge A1 Movers / GET 3 Term 1 dataset or incorporate specific booklet/bridging text provided by the user).

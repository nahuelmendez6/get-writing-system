# Current Active Task

## Task Metadata
- **Task ID**: `HW-AI-04` *(sub-fases `HW-AI-04`, `HW-BE-07`, `HW-DATA-02`, `HW-FE-04`, `HW-QA-02`)*
- **Backlog Source**: `docs/backlog/curriculum-ingestion-plan.md` & `docs/backlog/homework-backlog.md`
- **Branch**: `homework_agent_branch`
- **Phase**: `HW FASE 6: Escalado Multi-Nivel — Automatización Dual de Carga Curricular (CLI + Web)`
- **Title**: Ingesta Curricular Asistida por IA (`curriculum_ingestor_graph`), CLI Técnico y Panel Web de Dirección (`/curriculum`)
- **Current State**: `COMPLETED`
- **Assigned Agent**: `Committer` (completed)
- **Dependencies**: `HW-DATA-01` (`COMPLETED`), `HW-DEMO-01` (`COMPLETED`)

## Progress Tracking
- [x] Planning (`Planner`) $\rightarrow$ `docs/backlog/curriculum-ingestion-plan.md` & `tasks/HW-AI-04/task_spec.md`
- [x] Implementation (`Implementer`) $\rightarrow$ `tasks/HW-AI-04/implementation_report.md`
- [x] Verification (`Tester`) $\rightarrow$ `ai_service` 138/138 tests, `backend` 103/103 tests (`ruff` + `mypy --strict` 0 errors), `frontend` 21/21 tests + production build
- [x] Documentation (`Documenter`) $\rightarrow$ `tasks/HW-AI-04/documentation_report.md`
- [x] Version Control (`Committer`) $\rightarrow$ `tasks/HW-AI-04/commit_report.md`

## Active Artifacts
- **Implementation Plan**: `docs/backlog/curriculum-ingestion-plan.md`
- **Task Spec**: `tasks/HW-AI-04/task_spec.md` (and `tasks/HW-AI-04/task_spec.json`)
- **Implementation Report**: `tasks/HW-AI-04/implementation_report.md`
- **Documentation Report**: `tasks/HW-AI-04/documentation_report.md` (and `tasks/HW-AI-04/documentation_report.json`)
- **Commit Report**: `tasks/HW-AI-04/commit_report.md`
- **User Documentation**: `docs/MANUAL_DE_USUARIO.md` & `docs/guias/GUIA_{DIRECCION,DOCENTES,ALUMNOS,FAMILIAS}.md`

## Context & Execution Notes
`HW-AI-04` (Automatización Dual de Carga Curricular CLI + Web) completada, documentada y commiteada en `homework_agent_branch`.
Siguientes tareas pendientes del piloto GET 3: **HW FASE 5** (`HW-SEC-01`, `HW-BE-07` métricas piloto, `HW-OPS-01`).

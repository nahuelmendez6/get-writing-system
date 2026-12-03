# Current Active Task

## Task Metadata
- **Task ID**: `HW-BE-01`
- **Backlog Source**: `docs/backlog/homework-backlog.md`
- **Branch**: `homework_agent_branch`
- **Phase**: `HW FASE 1: Base Curricular Multi-Nivel y Panel Semanal Docente`
- **Title**: TAREA 1.1. Modelado Curricular, Bandas Privadas y Registro Semanal
- **Current State**: `READY_FOR_PLANNING`
- **Assigned Agent**: `Planner`
- **Iteration / Retry Count**: `0 / 3`
- **Dependencies**: `BE-02` (Base de datos/ORM), `BE-05` (Cursos y Matrículas)

## Progress Tracking
- [ ] Planning (`Planner`) $\rightarrow$ `tasks/HW-BE-01/task_spec.md`
- [ ] Implementation (`Implementer`) $\rightarrow$ `tasks/HW-BE-01/implementation_report.md`
- [ ] Verification (`Tester`) $\rightarrow$ `tasks/HW-BE-01/test_report.md`
- [ ] Documentation (`Documenter`) $\rightarrow$ `tasks/HW-BE-01/documentation_report.md`
- [ ] Version Control (`Committer`) $\rightarrow$ `tasks/HW-BE-01/commit_report.md`

## Active Artifacts
- **Backlog Specification**: `docs/backlog/homework-backlog.md`
- **Task Spec**: *(pending — to be created by Planner under `tasks/HW-BE-01/`)*

## Context & Execution Notes
Branch `homework_agent_branch` has been initialized from local `main` (`d834961`) to prioritize **Agente 3: Deberes Inteligentes (Piloto GET 3)**.
Original Writing Platform Phases 3–7 are paused in `state/EXECUTION_STATUS.md`.
Planner should inspect existing backend ORM models (`backend/app/models/`), Alembic migrations (`backend/alembic/`), and FastAPI app setup before specifying `HW-BE-01` (especially verifying the current state of `Course` and `CourseEnrollment` / `StudentLicense` dependencies in `backend/`).

# Input Contract — Planner Agent

## 1. Input Sources
The Planner agent consumes information from the following canonical files:

1. **Backlog & Requirements**:
   - **Active Priority Backlog (Branch `homework_agent_branch`)**: `docs/backlog/homework-backlog.md` — Agente 3: Deberes Inteligentes (Phases 1–6, task IDs `HW-BE-*`, `HW-FE-*`, `HW-AI-*`, `HW-DATA-*`, `HW-QA-*`, `HW-SEC-*`, `HW-OPS-*`), including its architectural principles, acceptance criteria, and Definition of Done.
   - **Paused Original Backlog (Writing Platform)**: `backlog` and `requirements` (RF-01 to RF-17) — Phases 3–7 are temporarily paused on this branch; consult only as reference for shared base models/contracts (`User`, `Course`, `CourseEnrollment`, `StudentLicense`, `BE-08`, `BE-14`, `SEC-01`).
2. **System Knowledge**:
   - `knowledge/PROJECT_CONTEXT.md`
   - `knowledge/ARCHITECTURE.md`
   - `knowledge/TECHNOLOGY_STACK.md`
   - `knowledge/BUSINESS_RULES.md`
   - `knowledge/SECURITY_RULES.md`
   - `knowledge/CODING_STANDARDS.md`
3. **Current State**:
   - `state/CURRENT_TASK.md`: Current task metadata and phase assignment.
   - `state/EXECUTION_STATUS.md`: Overall backlog status.
   - `state/AGENT_HANDOFF.md`: Incoming handoff payload.
4. **Codebase State**:
   - File system inspection of `/backend`, `/ai_service`, `/frontend`, and existing Alembic migrations.

## 2. Pre-conditions
- The target task in `state/CURRENT_TASK.md` must be in `READY_FOR_PLANNING` or `BACKLOG` state.
- All pre-requisite backlog tasks must be in `COMPLETED` state in `state/EXECUTION_STATUS.md`.

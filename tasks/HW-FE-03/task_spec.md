# Task Specification: HW-FE-03 — Panel Docente de Seguimiento (Vista Espejo) e Informe Familiar Móvil

## 1. Metadata
- **Task ID**: `HW-FE-03`
- **Backlog Reference**: `HW-FE-03` (FASE 4 — TAREA 4.4 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `frontend` (`frontend/src/features/homework/`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `frontend/src/features/homework/`)
  - `HW-PRINCIPLE-1.5` (Privacidad de bandas y cero PII en `/family-report/:token`)
  - `HW-PRINCIPLE-1.6` (Transparencia docente total — Vista Espejo exacta)
  - `HW-FE-03` (Dashboard semanal docente, Vista Espejo, gestión de resúmenes y página pública móvil familiar)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir la interfaz docente de seguimiento semanal (`HomeworkCourseDashboardPage`), el drawer de Vista Espejo exacta del alumno (`StudentMirrorDrawer`), la pestaña de edición y envío de resúmenes en castellano (`FamilySummariesTab`) y la página pública móvil para padres (`/family-report/:token`, `FamilyReportPage`), cerrando completamente la **Fase 4**.

---

## 3. Implementation Details
1. **Strict TypeScript Contracts (`types/monitoring.ts`)**: 1:1 with `HW-BE-06` schemas, 0 `any`.
2. **HTTP & DEV Preview Client (`api/monitoringApi.ts`)**: Consumes all 8 `HW-BE-06` endpoints + DEV-only preview client (disabled in production) supporting `/homework/dashboard` and `/family-report/demo`.
3. **Teacher Course Dashboard (`pages/HomeworkCourseDashboardPage.tsx`)**:
   - Active alerts section (individual & group) with `"Marcar como vista"`.
   - Student × Week matrix (L–J checks, Friday Mini-Quiz score, streak, private band, `"Copiar enlace semanal"`, alert badges).
   - Tabs for `"Seguimiento semanal"` and `"Resúmenes para familias"`, plus link to `/homework` weekly checklist.
4. **Student Mirror View (`components/monitoring/StudentMirrorDrawer.tsx`)**:
   - Exact daily packs, exercises, Attempt 1 & Attempt 2 responses, hints shown, and color-coded SRS mastery table (rojo/ámbar/verde).
5. **Family Summaries Tab (`components/monitoring/FamilySummariesTab.tsx`)**:
   - List summaries, inline edit before approving (preserving immutable AI original), `"Enviar por email"`, `"Copiar texto para WhatsApp"`, and `"Abierto por la familia"` badge.
6. **Public Mobile Family Report (`pages/FamilyReportPage.tsx`, route `/family-report/:token`)**:
   - Fast mobile-first layout with Get Idiomas branding, days practiced, Friday quiz score, and the 4 warm Spanish blocks (zero `learning_band`, zero surname/email).

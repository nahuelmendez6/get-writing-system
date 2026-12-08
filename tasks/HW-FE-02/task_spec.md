# Task Specification: HW-FE-02 — Interfaz del Alumno (`HomeworkPlayerPage`)

## 1. Metadata
- **Task ID**: `HW-FE-02`
- **Backlog Reference**: `HW-FE-02` (FASE 3 — TAREA 3.3 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `frontend` (`frontend/src/features/homework/`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `frontend/src/features/homework/`)
  - `HW-PRINCIPLE-1.4` (Cero chat libre con menores — solo arquetipos interactivos cerrados)
  - `HW-PRINCIPLE-1.5` (Cero exposición de `learning_band` ni PII del alumno)
  - `HW-FE-02` (Player móvil/tablet del alumno, rutas `/hw/:token` y `/student/homework`, tema adaptable por edad)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir la interfaz interactiva de deberes del alumno (`HomeworkPlayerPage`) para completar el MVP vertical de Fase 3, soportando acceso directo mediante enlace semanal (`/hw/:token` para Primaria) y acceso autenticado (`/student/homework` para Adolescentes), tema visual adaptable según `age_min / age_max`, pantalla de bienvenida semanal, tarjetas táctiles cerradas para todos los arquetipos (cero chat libre), feedback inmediato con pista tras 1º fallo, celebración de estrellas/racha/insignias y cierre claro de misión diaria.

---

## 3. Implementation Details
1. **Strict TypeScript Contracts (`types/studentSession.ts`)**: Synchronized 1:1 with `HW-BE-03` & `HW-BE-04` (`StudentHomeworkSessionResponse`, `StudentExercisePublic`, `HomeworkAnswerSubmitRequest`, `HomeworkAnswerResultResponse`), 0 `any`, never referencing `learning_band`.
2. **HTTP & DEV Preview Client (`api/studentHomeworkApi.ts`)**: Consumes `/api/v1/homework/session/{token}`, `/api/v1/homework/session/{token}/answer`, `/api/v1/homework/my-session`, and `/api/v1/homework/my-session/answer`, plus DEV-only interactive preview client for local demo (`/hw/demo` or `/student/homework` without backend token).
3. **Closed-Archetype Interactive Cards (`components/player/`)**:
   - `MultipleChoiceCard.tsx`
   - `DialogueResponseCard.tsx`
   - `FillBlankBankCard.tsx`
   - `WordUnscrambleCard.tsx`
   - `BucketSortCard.tsx`
   - `ShortTextClozeCard.tsx`
   - Exhaustive support for `phonics_sound_match` via touchable sound-option card.
4. **Player Page & Routes (`pages/HomeworkPlayerPage.tsx`, `routes/AppRoutes.tsx`, `components/layout/Sidebar.tsx`)**:
   - Public `/hw/:token` route (no auth redirect) and authenticated `/student/homework` route for `STUDENT`.
   - Age-adaptive theme helper (`resolvePlayerTheme(ageMin, ageMax)` → `primary` vs `teen`).
   - Welcome screen, progress bar (`X / N`), gentle hint banner, completion screen (`"¡Misión de hoy completada! Vuelve mañana para otros 10 minutos"`), and Loading / Pending / Error / Empty states.

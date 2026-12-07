# Task Specification: HW-FE-01 — Vista Docente: "Visto esta semana" y Gestión Privada de Bandas

## 1. Metadata
- **Task ID**: `HW-FE-01`
- **Backlog Reference**: `HW-FE-01` (FASE 1 — TAREA 1.4 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `frontend` (`frontend/src/features/homework/` + entrada de navegación/ruta docente-admin en `Sidebar.tsx` y `AppRoutes.tsx`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `frontend/src/features/homework/` sin alterar Writing)
  - `HW-PRINCIPLE-1.4` (Cero chat libre con menores; solo controles estructurados)
  - `HW-PRINCIPLE-1.5` (Privacidad estricta de `learning_band` — uso exclusivo `ADMIN` y `TEACHER`)
  - `HW-FE-01` (Vista Docente "Visto esta semana" en < 60 segundos y `CourseBandsDrawer`)
- **Author**: Planner Agent
- **Date**: `2026-12-07`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir la interfaz docente de FASE 1 del módulo aislado **Agente 3: Deberes Inteligentes** dentro de `frontend/src/features/homework/`, integrada de forma no intrusiva junto al corrector de Writings para que un profesor (`TEACHER`) o administrador (`ADMIN`) pueda:

1. Acceder desde la navegación lateral existente (**"Deberes IA"**) sin exponer rutas ni entradas de menú a `STUDENT`.
2. Seleccionar curso y semana activa (normalizada siempre al lunes de la semana) y consultar el árbol curricular ordenado (`Libro / Booklet`, `Bridging`, `Phonics`) con buscador instantáneo, pestañas por tipo de unidad, acordeones colapsables y checkboxes rápidos (incluyendo selección rápida por unidad).
3. Visualizar etiquetas discretas **"Ya visto en semana X"** sobre los ítems ya marcados en semanas previas para el curso seleccionado.
4. Añadir notas semanales opcionales (**"Foco o error frecuente de esta semana"**), guardar borrador (`POST`/`PATCH`) o publicar la semana (`POST .../publish`) mediante un modal de confirmación resumen en menos de 60 segundos.
5. Abrir el cajón lateral privado **`CourseBandsDrawer.tsx`** para ajustar la banda (`Support / Core / Plus`) de cada alumno con **guardado optimista y rollback ante error**, mostrando de forma prominente el aviso: *"Uso interno docente: esta banda nunca es visible para alumnos ni familias"*.
6. Manejar de forma completa los estados `Loading`, `Empty`, `Error` (parseando `StandardErrorResponse` del backend) y `Success`.

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Inspection
- **Framework y herramientas (`frontend/`)**: React 18.3, TypeScript 5.6 (`strict: true`), Vite 6, Tailwind CSS 3.4, `react-router-dom` 6.28, `lucide-react`.
- **Componentes UI reutilizables**: `Button`, `Modal`, `EmptyState`, `LoadingSpinner` (`frontend/src/components/ui/`) y `useToast` (`frontend/src/contexts/ToastContext.tsx`).
- **Layout y autenticación actual**:
  - `Sidebar.tsx` define secciones separadas `adminSections`, `teacherSections` y `studentSections`.
  - `AppRoutes.tsx` gestiona rutas autenticadas dentro de `AppLayout` usando `useAuth()` (`role: 'admin' | 'teacher' | 'student'`).
  - Dado que `FE-01` (`TASK-3.1`) aún usa `mockAuthService`, el cliente API de Homework debe atacar los endpoints reales de `HW-BE-02` (`/api/v1/homework/...`) con token Bearer JWT cuando exista sesión backend (`get_access_token` en `localStorage` o en producción), y ofrecer únicamente en modo desarrollo (`import.meta.env.DEV` sin token JWT) un adaptador local de vista previa con datos reales del currículo GET 3 (sin PII) para permitir inspección inmediata sin romper producción.

### 3.2. Pre-requisite Tasks
- `HW-BE-02` (`COMPLETED`): expone los 9 endpoints REST y los contratos Pydantic exactos bajo `/api/v1/homework`.

---

## 4. Implementation Details

### 4.1. Directory Structure (`frontend/src/features/homework/`)
```text
frontend/src/features/homework/
├── types/
│   └── homework.ts                  # Tipos TS estrictos sincronizados con HW-BE-02 Pydantic
├── utils/
│   ├── weekUtils.ts                 # Cálculo y formateo de lunes de semana activa
│   └── treeUtils.ts                 # Filtrado instantáneo, contadores y formato "Ya visto en semana X"
├── api/
│   ├── homeworkApi.ts               # Cliente HTTP real + HomeworkApiError (StandardErrorResponse)
│   └── homeworkPreviewClient.ts     # Adaptador DEV-only sin PII cuando no hay JWT activo
├── components/
│   ├── CurriculumUnitAccordion.tsx  # Árbol colapsable de unidades + checkboxes rápidos + badge "Ya visto"
│   ├── PublishWeeklyLogModal.tsx    # Modal de confirmación resumen antes de publicar
│   └── CourseBandsDrawer.tsx        # Cajón lateral privado de bandas Support/Core/Plus con guardado optimista
└── pages/
    └── WeeklyLogChecklistPage.tsx   # Vista docente principal "Visto esta semana"
```

### 4.2. Strict TypeScript Contracts (`types/homework.ts`)
Sincronizados 1:1 con `backend/app/homework/schemas.py` (`HW-BE-02`):
- `UnitType = 'book' | 'bridging' | 'phonics'`
- `CurriculumItemType = 'vocabulary' | 'grammar' | 'phonics' | 'bridging' | 'reading_writing' | 'listening'`
- `WeeklyLogStatus = 'draft' | 'published'`
- `EnrollmentStatus = 'active' | 'inactive' | 'completed'`
- `LearningBand = 'support' | 'core' | 'plus'`
- `CurriculumProfileSummary`, `ItemCoveredWeek`, `CurriculumItemTree`, `CurriculumUnitTree`, `CurriculumProfileTree`
- `WeeklyClassLog`, `WeeklyClassLogCreatePayload`, `WeeklyClassLogUpdatePayload`, `WeeklyClassLogPublishResponse`
- `CourseEnrollmentTeacher`, `LearningBandUpdatePayload`, `CourseRosterStudent`, `CourseRosterResponse`
- `StandardApiErrorPayload` (`{ detail: { error_code: string; message: string; details: Record<string, unknown> } }`)
- `HomeworkCourseOption` (metadata de curso seleccionable en la vista docente).

### 4.3. API Client & Error Handling (`api/homeworkApi.ts`)
- Implementa la interfaz `HomeworkApiClient` con los métodos:
  - `listProfiles()` → `GET /api/v1/homework/curriculum/profiles`
  - `getProfileTree(profileId, courseId?)` → `GET /api/v1/homework/curriculum/profiles/{profileId}/tree?course_id=...`
  - `getCourseRoster(courseId)` → `GET /api/v1/homework/courses/{courseId}/roster`
  - `updateStudentBand(courseId, studentId, payload)` → `PATCH /api/v1/homework/courses/{courseId}/enrollments/{studentId}/band`
  - `createWeeklyLog(payload)` → `POST /api/v1/homework/weekly-logs`
  - `listWeeklyLogs(courseId)` → `GET /api/v1/homework/weekly-logs?course_id=...`
  - `getWeeklyLog(logId)` → `GET /api/v1/homework/weekly-logs/{logId}`
  - `updateWeeklyLog(logId, payload)` → `PATCH /api/v1/homework/weekly-logs/{logId}`
  - `publishWeeklyLog(logId)` → `POST /api/v1/homework/weekly-logs/{logId}/publish`
- Parsea `StandardErrorResponse` en `HomeworkApiError` (con `status`, `errorCode`, `message`, `details`) para mostrar mensajes claros de validación, conflicto (`409`), autorización (`401`/`403`) y red.
- En producción (`!import.meta.env.DEV`) siempre usa `HttpHomeworkApiClient` real.

### 4.4. Navigation & Route Guard Integration
- `frontend/src/components/layout/Sidebar.tsx`:
  - Añadir ítem `{ to: '/homework', label: 'Deberes IA', icon: ClipboardCheck }` en `adminSections` y `teacherSections` junto a las secciones de Writings.
  - No añadir nada en `studentSections`.
- `frontend/src/routes/AppRoutes.tsx`:
  - Añadir ruta `/homework` renderizando `WeeklyLogChecklistPage` exclusivamente si `role === 'admin' || role === 'teacher'`, redirigiendo `student` a `/dashboard`.

### 4.5. UI Components & < 60s Teacher Workflow
1. **`WeeklyLogChecklistPage.tsx`**:
   - Selector de curso + selector de semana normalizado a lunes (`getMondayIsoDate`, flechas semana anterior/siguiente, botón "Hoy", input `type="date"` ajustado al lunes).
   - Pestañas por tipo de unidad (`Todos`, `Libro / Booklet`, `Bridging`, `Phonics`) con contadores dinámicos + filtro de trimestre (`Todos`, `T1`, `T2`, `T3`) + buscador instantáneo por título, código y contenido.
   - Panel de notas opcionales **"Foco o error frecuente de esta semana"** (`teacher_notes`, máximo 2000 caracteres).
   - Botones **"Guardar borrador"** (o **"Guardar cambios"** en publicado) y **"Publicar deberes de la semana"** (abre `PublishWeeklyLogModal`, guarda borrador automáticamente si hay cambios sin guardar y ejecuta `publishWeeklyLog`).
   - Estados explícitos `Loading`, `Empty`, `Error` (con botón Reintentar) y `Success` (banner inline + toast).
2. **`CurriculumUnitAccordion.tsx`**:
   - Acordeón colapsable por unidad con badge de tipo, trimestre, unidad emparejada (`paired_unit_code`), contador `seleccionados / total` y botón rápido para marcar/desmarcar toda la unidad.
   - Checkboxes rápidos por ítem con etiqueta discreta **"Ya visto en semana X"** para coberturas de semanas distintas a la semana activa.
3. **`PublishWeeklyLogModal.tsx`**:
   - Resumen de curso, semana (`week_start_date`), listado de ítems seleccionados y vista previa de `teacher_notes`, con botón de confirmación y manejo de errores del backend (`409 WEEKLY_LOG_EMPTY_ITEMS`, `WEEKLY_LOG_ALREADY_PUBLISHED`).
4. **`CourseBandsDrawer.tsx`**:
   - Panel lateral deslizable con aviso visual permanente: **"Uso interno docente: esta banda nunca es visible para alumnos ni familias"**.
   - Control segmentado `Support / Core / Plus` por alumno con **guardado optimista** y rollback automático + mensaje de error si la petición `PATCH` falla.
   - Contadores de distribución (`Support`, `Core`, `Plus`) y estados `Loading`, `Empty`, `Error` y `Success`.

---

## 5. Security, Privacy & Compliance
- **Aislamiento de rol en frontend**: `/homework` y la entrada "Deberes IA" solo existen para `admin` y `teacher`; un `student` es redirigido automáticamente a `/dashboard`.
- **Privacidad de `learning_band`**: nunca aparece en vistas de estudiante ni en logs de consola; `CourseBandsDrawer` muestra aviso explícito de uso interno docente.
- **Sin llamadas a `ai_service`**: el frontend solo se comunica con el backend (`/api/v1/homework/...`).
- **Sin datos de demo en producción**: `homeworkPreviewClient` queda deshabilitado cuando `import.meta.env.PROD` es verdadero.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Navegación y carga del árbol curricular con historial semanal
- **Given**: Un docente o administrador autenticado accede a `/homework` desde la barra lateral "Deberes IA".
- **When**: Selecciona un curso y una semana (lunes).
- **Then**: Se renderiza el árbol ordenado por pestañas (`Libro / Booklet`, `Bridging`, `Phonics`), los ítems cubiertos en semanas previas muestran "Ya visto en semana X" y el buscador filtra instantáneamente.

### Scenario 2: Guardado de borrador y publicación con modal resumen en < 60 segundos
- **Given**: El docente marca uno o varios ítems y opcionalmente escribe en "Foco o error frecuente de esta semana".
- **When**: Pulsa "Guardar borrador" y luego "Publicar deberes de la semana" confirmando en el modal.
- **Then**: Se invocan los endpoints de `HW-BE-02` (`POST`/`PATCH` y `POST .../publish`), el estado pasa a `Publicado` con feedback `Success` y sin regresiones en Writing.

### Scenario 3: Gestión privada de bandas con guardado optimista y rollback
- **Given**: El docente abre `CourseBandsDrawer` desde la vista semanal.
- **When**: Cambia un alumno de `Core` a `Support` (éxito) y luego intenta cambiar otro alumno mientras la API devuelve error (`403`/`500`).
- **Then**: El aviso de privacidad docente es visible en todo momento; el cambio exitoso se refleja al instante y el fallido revierte a la banda previa mostrando el error.

### Scenario 4: Estados UI (`Loading`, `Empty`, `Error`, `Success`) y protección frente a `STUDENT`
- **Given**: Respuestas vacías, errores `401`/`403`/`409`/`422` del backend o navegación por un usuario con rol `student`.
- **When**: Se cargan las vistas o un estudiante intenta acceder a `/homework`.
- **Then**: Se muestran estados `Loading`/`Empty`/`Error`/`Success` bien formateados con `StandardErrorResponse`, y el rol `student` no ve el enlace ni puede acceder a la ruta.

---

## 7. Definition of Done Checklist
- [ ] Estructura `frontend/src/features/homework/{types,utils,api,components,pages}` creada y aislada.
- [ ] Entrada "Deberes IA" integrada en `Sidebar.tsx` (solo `admin`/`teacher`) y ruta protegida `/homework` en `AppRoutes.tsx`.
- [ ] Tipos TypeScript estrictos sincronizados con `HW-BE-02` (`strict: true`, cero `any`).
- [ ] `WeeklyLogChecklistPage.tsx`, `CurriculumUnitAccordion.tsx`, `PublishWeeklyLogModal.tsx` y `CourseBandsDrawer.tsx` implementados con los 4 estados UI.
- [ ] Tests automatizados (`node --test` vía `esbuild`) cubriendo utilidades de semana/árbol, cliente HTTP + errores `StandardErrorResponse`, lógica optimista con rollback y renderizado SSR de componentes.
- [ ] `npm run build` (`tsc -b && vite build`) pasando con 0 errores y 0 regresiones en el módulo de Writing.

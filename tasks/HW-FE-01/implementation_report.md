# Implementation Report: HW-FE-01 — Vista Docente: "Visto esta semana" y Gestión Privada de Bandas

## 1. Metadata
- **Task ID**: `HW-FE-01`
- **Implementer**: Implementer Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Status**: `COMPLETED`

---

## 2. Summary of Changes
Se implementó la vista docente de FASE 1 para el **Agente 3: Deberes Inteligentes** de forma aislada dentro de `frontend/src/features/homework/`, integrada en el layout existente junto al módulo de Writings sin modificar ninguna funcionalidad de Writing:

1. **Estructura modular y tipos TypeScript estrictos (`types/`, `utils/`)**:
   - `frontend/src/features/homework/types/homework.ts`: contratos TypeScript estrictos (`strict: true`, cero `any`) sincronizados 1:1 con los esquemas Pydantic de `HW-BE-02` (`CurriculumProfileSummary`, `CurriculumProfileTree`, `CurriculumUnitTree`, `CurriculumItemTree`, `ItemCoveredWeek`, `WeeklyClassLog`, `WeeklyClassLogPublishResponse`, `CourseRosterResponse`, `CourseEnrollmentTeacher`, `StandardApiErrorPayload`).
   - `frontend/src/features/homework/utils/weekUtils.ts`: normalización determinista al lunes de la semana activa (`toMondayIsoDate`, `shiftMondayIsoDate`, `getCurrentMondayIsoDate`, `formatWeekRangeLabel`, `formatShortWeekBadge`).
   - `frontend/src/features/homework/utils/treeUtils.ts`: filtrado instantáneo por tipo de unidad, trimestre y texto libre, conteo por pestañas, etiquetas `"Ya visto en semana X"` y helpers puros de actualización optimista y rollback de bandas.
2. **Capa API REST y adaptador de vista previa solo en desarrollo (`api/`)**:
   - `frontend/src/features/homework/api/homeworkApi.ts`: cliente HTTP `HttpHomeworkApiClient` apuntando estrictamente a los 9 endpoints `/api/v1/homework/*` del backend con `Authorization: Bearer <token>` y `HomeworkApiError` para parsear `StandardErrorResponse` (`400`, `401`, `403`, `404`, `409`, `422`, `NETWORK_ERROR`).
   - `frontend/src/features/homework/api/homeworkPreviewClient.ts`: adaptador en memoria sin PII exclusivamente activo en `import.meta.env.DEV` cuando no hay JWT almacenado; en `import.meta.env.PROD` siempre usa `HttpHomeworkApiClient`.
3. **Componentes UI y flujo docente < 60 segundos (`components/`, `pages/`)**:
   - `CurriculumUnitAccordion.tsx`: árbol colapsable por unidad con badges (`Libro / Booklet`, `Bridging`, `Phonics`, trimestre, unidad emparejada), checkboxes rápidos, acción rápida "Marcar/Quitar unidad" y etiqueta discreta `"Ya visto en semana X"`.
   - `PublishWeeklyLogModal.tsx`: modal de confirmación resumen con curso, semana, listado de ítems, vista previa de notas y manejo de errores del backend.
   - `CourseBandsDrawer.tsx`: cajón lateral privado con selector segmentado `Support / Core / Plus`, guardado optimista con rollback ante error, distribución de bandas, estados `Loading`/`Empty`/`Error`/`Success` y aviso permanente *"Uso interno docente: esta banda nunca es visible para alumnos ni familias"*.
   - `WeeklyLogChecklistPage.tsx`: selector de curso y semana (lunes), pestañas `Todos / Libro / Booklet / Bridging / Phonics`, filtro por trimestre (`T1–T3`), buscador instantáneo, campo `"Foco o error frecuente de esta semana"`, botones `"Guardar borrador"` y `"Publicar deberes de la semana"`, y todos los estados `Loading`, `Empty`, `Error` y `Success`.
4. **Integración de navegación y protección de ruta**:
   - `frontend/src/components/layout/Sidebar.tsx`: añadida entrada `"Deberes IA"` (`/homework`) exclusivamente en `adminSections` y `teacherSections` (ausente en `studentSections`).
   - `frontend/src/routes/AppRoutes.tsx`: registrada ruta `/homework` restringida a `role === 'admin' || role === 'teacher'` (redirige `student` a `/dashboard`).

---

## 3. Files Created & Modified
- **Created**:
  - `frontend/src/features/homework/types/homework.ts`
  - `frontend/src/features/homework/utils/weekUtils.ts`
  - `frontend/src/features/homework/utils/treeUtils.ts`
  - `frontend/src/features/homework/api/homeworkApi.ts`
  - `frontend/src/features/homework/api/homeworkPreviewClient.ts`
  - `frontend/src/features/homework/components/CurriculumUnitAccordion.tsx`
  - `frontend/src/features/homework/components/PublishWeeklyLogModal.tsx`
  - `frontend/src/features/homework/components/CourseBandsDrawer.tsx`
  - `frontend/src/features/homework/pages/WeeklyLogChecklistPage.tsx`
  - `frontend/tests/homework.test.tsx`
- **Modified**:
  - `frontend/src/components/layout/Sidebar.tsx`
  - `frontend/src/routes/AppRoutes.tsx`
  - `frontend/package.json`
- **Migrations Created**: None.

---

## 4. Preflight Checks
- `npm test` (`esbuild` + `node --test`): **PASS** (11/11 tests passing)
- `npm run build` (`tsc -b && vite build`): **PASS** (0 errors)
- `npx tsc --noEmit`: **PASS** (0 errors)
- Strict typing check (`any` scan on `src/features/homework/`): **PASS** (0 occurrences)

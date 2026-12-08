# Task Specification — `HW-DEMO-01`

**ID**: `HW-DEMO-01`  
**Phase**: `HW FASE 4.5 — Preparación de Demo Real (Siguiente a ejecutar)`  
**Title**: Login Real JWT, Backoffice de Usuarios/Cursos y Limpieza Total de Prototipo para Demo  
**Target Modules**: `backend`, `frontend`  
**Status**: `PLANNED (NEXT)`  
**Dependencies**: `HW-BE-06`, `HW-FE-03`  
**Date**: 2026-12-08

---

## 1. Contexto y Objetivo

Una vez completada al 100% la Fase 4 de Agente 3 (Deberes Inteligentes), el objetivo de `HW-DEMO-01` es dejar la plataforma **100% lista para una demostración real end-to-end**, eliminando todo rastro de prototipo/demo en la interfaz y conectando autenticación, usuarios, cursos y vistas de Deberes IA exclusivamente a datos reales persistidos en la base de datos.

### Decisiones aprobadas por el usuario
1. **Navegación 100% funcional**: El menú lateral (`Sidebar.tsx`) mostrará **únicamente las secciones funcionales conectadas a BD real** (`Deberes IA`, `Seguimiento Deberes`, `Mis Deberes`, `Gestión de Usuarios`, `Cursos`), ocultando las pantallas legacy de Writing con datos mock (`Submissions Inbox`, `Cambridge Assignments`, `Online Writing Editor`, `Upload Handwritten Essay`, etc.).
2. **Política de contraseña inicial**: La contraseña inicial de cada usuario al darse de alta en el backoffice es su **DNI**, hasheado de inmediato en `User.password_hash` con `hashlib.scrypt` + salt aleatorio (nunca almacenado en claro en BD, nunca expuesto en JWT, logs ni vistas públicas).
3. **Cero controles de prototipo/demo**: Se eliminan todos los selectores de cambio de rol, botones de login rápido 1-click, botones de impersonación (`Switch`), banners de `"Modo vista previa local"` y fallbacks automáticos a clientes `DevPreview*` en tiempo de ejecución.

---

## 2. Alcance Técnico Detallado

### 2.1 Backend (`backend/app/`)
1. **Hashing de contraseñas (`backend/app/core/security.py`)**:
   - Implementar `hash_password(plain: str) -> str` y `verify_password(plain: str, stored_hash: str) -> bool` usando `hashlib.scrypt` + `os.urandom(16)` + `hmac.compare_digest` (cero dependencias externas, `mypy --strict`).
2. **Autenticación JWT Real (`backend/app/api/v1/endpoints/auth.py`, `backend/app/schemas/auth.py`)**:
   - `POST /api/v1/auth/login`: recibe `{ email, password }`, verifica `User.is_active` y `verify_password`, emite JWT HS256 (`create_access_token`) con `sub` y `role` (cero PII en claims) y devuelve `{ access_token, token_type: "bearer", user }`.
   - `GET /api/v1/auth/me`: requiere Bearer JWT válido y devuelve perfil del usuario autenticado (`id`, `email`, `first_name`, `full_name`, `role`, `is_active`).
   - `POST /api/v1/auth/change-password`: permite al usuario autenticado cambiar su contraseña validando la actual.
3. **Backoffice de Usuarios (`backend/app/api/v1/endpoints/users.py`, `backend/app/schemas/users.py`) — estrictamente `ADMIN`**:
   - `GET /api/v1/users`: listado con búsqueda (`q`) y filtro por `role`, incluyendo cursos asignados/matriculados.
   - `POST /api/v1/users`: crea usuario (`first_name`, `full_name`, `email`, `dni` como contraseña inicial hasheada en `password_hash`, `role`, `birth_date` opcional, `course_ids` opcionales para asignar como docente o matricular como alumno con `learning_band="core"`).
   - `PATCH /api/v1/users/{user_id}`: actualiza `first_name`, `full_name`, `email`, `role`, `is_active` y permite restablecer contraseña opcionalmente.
   - `DELETE /api/v1/users/{user_id}`: desactiva o elimina cuenta protegiendo contra auto-eliminación del admin activo.
4. **Gestión de Cursos y Matrículas (`backend/app/api/v1/endpoints/courses.py`, `backend/app/schemas/courses.py`)**:
   - `GET /api/v1/courses`: `ADMIN` ve todos los cursos; `TEACHER` sus cursos asignados; `STUDENT` sus cursos matriculados (incluyendo `curriculum_profile_id`, profesores asignados y recuento de alumnos).
   - `POST /api/v1/courses` (`ADMIN`): crea curso vinculado a un `CurriculumProfile` (p. ej. `GET_3`).
   - `POST /api/v1/courses/{course_id}/teachers` y `DELETE /api/v1/courses/{course_id}/teachers/{teacher_id}` (`ADMIN`).
   - `POST /api/v1/courses/{course_id}/enrollments` y `DELETE /api/v1/courses/{course_id}/enrollments/{student_id}` (`ADMIN`).
5. **Emisión real de enlace semanal por alumno (`backend/app/homework/routers.py`)**:
   - `POST /api/v1/homework/courses/{course_id}/students/{student_id}/weekly-link` (`ADMIN` / `TEACHER` asignado): genera o rota un `WeeklyAccessToken` real para el `WeeklyClassLog` publicado activo, guarda únicamente su hash SHA-256 en BD y devuelve `{ share_url, token, expires_at }` para el botón `"Copiar enlace semanal"`.
6. **Seed de Demo Real (`backend/app/core/seed_demo.py`)**:
   - Script CLI idempotente que carga currículo `GET 3` (`HW-DATA-01`), 1 `ADMIN`, 1 `TEACHER`, 3 `STUDENT` reales (contraseña inicial = DNI hasheado), 1 curso `GET 3` real vinculado al perfil `GET_3`, asignación del docente y matrículas activas.
7. **Registro de routers & OpenAPI**:
   - Registrar `auth`, `users`, `courses` en `backend/app/api/v1/router.py` y sincronizar `backend/openapi.json`.

### 2.2 Frontend (`frontend/src/`)
1. **Cliente HTTP de Auth y Backoffice (`frontend/src/services/authApi.ts`, `frontend/src/services/adminApi.ts`)**:
   - Llamadas reales con `fetch` + `Bearer` desde `localStorage['get_access_token']` (0 `any`).
2. **`AuthContext.tsx`**:
   - Reemplazar `mockAuthService` por `authApi` real (`login`, `logout`, verificación inicial con `GET /api/v1/auth/me` y cierre automático en `401`).
   - **Eliminar** `loginAsDemo` y `switchUser`.
3. **`LoginPage.tsx`**:
   - **Eliminar** las tarjetas `"Quick Demo Access (1-Click)"`, los valores precargados (`teacher@demo.com` / `20000002`) y los ejemplos de DNIs hardcodeados.
   - Presentación institucional limpia de **Get Idiomas** con email + contraseña (DNI inicial).
4. **Eliminación total de controles de prototipo en Layout y Navegación**:
   - **Eliminar archivo** `frontend/src/components/layout/DevRoleSwitcher.tsx` y quitarlo de `AppLayout.tsx`.
   - **`Navbar.tsx`**: eliminar switcher `"Mode: Admin | Teacher | Student"`, eliminar badge `"B2 First / C1 Advanced"` y quitar `ID: {dni}` de la cabecera; mostrar branding **Get Idiomas**, nombre del usuario y badge de rol real.
   - **`Sidebar.tsx`**: mostrar **solo secciones reales funcionales**:
     - `ADMIN`: `Deberes IA` (`/homework`), `Seguimiento Deberes` (`/homework/dashboard`), `Cursos` (`/courses`), `Usuarios` (`/users`).
     - `TEACHER`: `Deberes IA` (`/homework`), `Seguimiento Deberes` (`/homework/dashboard`), `Mis Cursos` (`/courses`).
     - `STUDENT`: `Mis Deberes` (`/student/homework`).
   - **`AppRoutes.tsx`**:
     - Proteger `/users` estrictamente a `role === 'admin'`.
     - Redirigir `/dashboard` e índice `/` al destino funcional real de cada rol (`ADMIN`/`TEACHER` → `/homework/dashboard` o `/homework`; `STUDENT` → `/student/homework`).
5. **Backoffice Real de Usuarios y Cursos**:
   - **`UserManagementPage.tsx` y `UserModal.tsx`**: conectar 100% a `/api/v1/users` y `/api/v1/courses`; **eliminar** botón `"Switch"`, **eliminar** columna DNI en claro, añadir campo `"DNI (Contraseña inicial)"` en alta, selector de cursos a asignar/matricular y opción de activar/desactivar o restablecer contraseña.
   - **`CourseListPage.tsx` y `CourseModal.tsx`**: conectar 100% a `/api/v1/courses` con selector de `CurriculumProfile` (`GET_3`), asignación de docentes y matrícula de alumnos.
6. **Conexión 100% real de Deberes IA (cero vista previa)**:
   - **`WeeklyLogChecklistPage.tsx`**: cargar cursos desde `GET /api/v1/courses`, eliminar banner `"Modo vista previa local"` y usar siempre `HttpHomeworkApiClient`.
   - **`HomeworkCourseDashboardPage.tsx`**: selector real de cursos desde `GET /api/v1/courses` (eliminar `DEFAULT_PILOT_COURSE_ID` hardcodeado), eliminar banner preview y conectar `"Copiar enlace semanal"` a `POST .../weekly-link`.
   - **`HomeworkPlayerPage.tsx` y `FamilyReportPage.tsx`**: eliminar badges/fallbacks automáticos a `DevPreview*` en runtime (manteniendo inyección por props solo para tests unitarios).

---

## 3. Criterios de Aceptación y Verificación

- [ ] `pytest` backend pasa al 100% incluyendo nueva suite `test_auth_and_backoffice.py` (`login`, `/me`, RBAC 403 en `/users`, alta con DNI hasheado, cursos/matrículas y emisión de `weekly-link`).
- [ ] `ruff check` y `mypy --strict` con 0 errores en backend.
- [ ] `cd frontend && npm test && npm run build` en verde con 0 errores de TypeScript (`tsc -b`).
- [ ] `DevRoleSwitcher.tsx` eliminado; búsqueda de `loginAsDemo`, `switchUser`, `Quick Demo Access`, `Modo vista previa local` devuelve 0 coincidencias en componentes productivos.
- [ ] Entorno vivo reiniciado sobre BD real migrada (`001..007`) y sembrada (`seed_demo.py`) permitiendo recorrido E2E real: Admin crea usuario con DNI → Docente publica semana y copia enlace real `/hw/{token}` → Alumno completa sesión → Docente inspecciona Vista Espejo y comparte `/family-report/{token}`.

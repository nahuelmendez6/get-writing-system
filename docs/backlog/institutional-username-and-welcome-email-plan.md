# Plan de Implementación — Usuarios Institucionales (`nombreapellido@getidiomas`) y Envío de Credenciales por Correo

**Versión:** 1.0  
**Estado:** Planificado (Pendiente de implementación)  
**Relación:** Extensión del backoffice de usuarios ([users.py](file:///home/nahuel/projects/get/project-root/backend/app/api/v1/endpoints/users.py)), autenticación ([auth.py](file:///home/nahuel/projects/get/project-root/backend/app/api/v1/endpoints/auth.py)) y [Manual de Alta de Usuarios](../guias/MANUAL_ALTA_USUARIOS.md)  
**Identificadores propuestos:** `AUTH-BE-01`, `AUTH-BE-02`, `AUTH-FE-01`, `AUTH-QA-01`

---

## 1. Objetivo y Decisiones Acordadas

Simplificar y estandarizar el inicio de sesión en Get Idiomas mediante la generación automática de un **nombre de usuario institucional** al dar de alta cada cuenta, acompañado del **envío automático de credenciales por correo electrónico** (con respaldo en pantalla cuando SMTP no esté configurado).

### Decisiones funcionales cerradas
1. **Alcance por rol:** aplica a **todos los roles** (`superadmin`, `admin`, `teacher`, `parent` y `student`), **manteniendo además** el acceso rápido por código para estudiantes (`/login/codigo`).
2. **Formato del nombre de usuario:** `nombreapellido@getidiomas`
   - Normalizado a minúsculas, sin espacios, sin tildes ni signos (`Sofía Navarro` → `sofianavarro@getidiomas`, `Íñigo Peña` → `inigopena@getidiomas`).
   - Desambiguación determinista ante homónimos mediante sufijo numérico creciente antes de `@`: `sofianavarro2@getidiomas`, `sofianavarro3@getidiomas`, etc.
3. **Separación entre `username` (login) y `email` (contacto real):**
   - `username` (`@getidiomas`) es un identificador de acceso interno, **no** un buzón real.
   - `email` conserva el correo electrónico real del usuario para poder entregar el email de credenciales, resúmenes semanales familiares y comunicaciones institucionales.
   - El inicio de sesión en `/login` aceptará **tanto `username` (`nombreapellido@getidiomas`) como `email` real** para garantizar compatibilidad total con cuentas existentes.
4. **Política de contraseñas iniciales preservada:**
   - **Docentes, Admins y SuperAdmin:** su **DNI** (mín. 4 caracteres, almacenado cifrado con `scrypt`).
   - **Padres / Familias:** `nombre+apellido` del primer hijo vinculado (minúsculas, sin espacios ni tildes).
   - **Estudiantes:** su **DNI** si se proporciona; en caso contrario, su **código rápido de alumno** (`student_access_code`, ej. `GET3-SOFIA-01`) se configura también como contraseña inicial para permitirles iniciar sesión en `/login` con `nombreapellido@getidiomas` además de seguir pudiendo entrar en `/login/codigo` únicamente con su código.
5. **Envío de credenciales por correo + respaldo visual:**
   - Al crear un usuario, el backend intenta enviar un email de bienvenida vía **SMTP** (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`).
   - **Destinatario:** el `email` real del usuario. Si se trata de un **estudiante sin correo propio**, se envía al correo del **padre/tutor vinculado** (si se asoció o creó uno en el alta).
   - **Resiliencia:** si `SMTP_HOST` no está configurado (ej. entorno local), no existe email destinatario o el servidor SMTP devuelve error, **el alta del usuario nunca falla**. En su lugar, la respuesta devuelve el estado de entrega y el mensaje formateado, y el frontend muestra una **tarjeta de credenciales recién generadas** lista para copiar y enviar manualmente por email o WhatsApp.

### Flujo de alto nivel

```mermaid
flowchart LR
    ADMIN["Dirección (UI Gestión de Usuarios)"] -->|"POST /api/v1/users"| API["Backend FastAPI"]
    API --> GEN["Generador de username<br/>nombreapellido@getidiomas"]
    API --> HASH["Hash scrypt de contraseña inicial<br/>(DNI / hijo / código alumno)"]
    GEN --> DB[("PostgreSQL / SQLite<br/>users.username + users.email")]
    HASH --> DB
    API --> MAIL{"¿Email real disponible<br/>y SMTP configurado?"}
    MAIL -->|"Sí"| SMTP["Envío correo de bienvenida<br/>(usuario + contraseña + URL)"]
    MAIL -->|"No / Error SMTP"| FALLBACK["Fallback no bloqueante<br/>delivery_channel = smtp_unconfigured / link_only"]
    SMTP --> RESP["201 Created + credentials_delivery<br/>(efímero, nunca persistido en claro)"]
    FALLBACK --> RESP
    RESP --> MODAL["Tarjeta UI de Credenciales<br/>(Copiar datos / mensaje WhatsApp)"]
```

### Invariantes de seguridad y privacidad
- **Cero almacenamiento en texto plano:** las contraseñas iniciales y los DNI nunca se guardan en BD ni en `audit_logs`; únicamente se almacenan en `users.password_hash` (`scrypt`).
- **Exposición estrictamente efímera:** la contraseña inicial (o el texto formateado con credenciales) solo se devuelve en la respuesta de creación (`POST /api/v1/users`) o de restablecimiento explícito, nunca en listados (`GET /api/v1/users`) ni en `/auth/me`.
- **Protección de menores:** para estudiantes sin correo personal, las credenciales solo pueden enviarse al correo verificado de un padre/tutor vinculado.

---

## 2. Fase 1 (`AUTH-BE-01`) — Modelo de Datos, Migración y Generador de `username`

### 2.1. Cambio en el modelo `User` (`backend/app/models/academic.py`)
Añadir columna única e indexada en `users`:
- `username: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)`
- Mantener `nullable=True` en el esquema para migración segura sin pérdida de datos en bases existentes, garantizando que toda alta nueva asigne `username`.

### 2.2. Migración Alembic y compatibilidad con SQLite demo
- Crear nueva migración en `backend/alembic/versions/` añadiendo la columna `username` + índice único `ix_users_username`.
- Incluir un script/utilidad idempotente de *backfill* (`python -m app.core.backfill_usernames`) para poblar `username` en cuentas ya existentes en `get_idiomas_demo.db` y entornos de producción sin sobrescribir usuarios ya asignados.

### 2.3. Utilidad de generación de `username` (`backend/app/core/student_code.py` o `backend/app/core/credentials.py`)
Implementar y testear:
- `USERNAME_DOMAIN = "getidiomas"`
- `normalize_username_local_part(full_name: str, first_name: str | None = None) -> str`:
  - Elimina diacríticos (`strip_diacritics`), convierte a minúsculas y quita todo carácter no alfanumérico (`Sofía Navarro` → `sofianavarro`, `José Mª Núñez` → `josemanunez`).
  - Fallback seguro (`usuario`) si el resultado queda vacío o con menos de 3 caracteres.
  - Límite razonable del local-part (ej. máx. 64 caracteres).
- `normalize_login_identifier(raw: str) -> str`:
  - Limpia espacios y convierte a minúsculas.
  - Acepta tanto correos estándar (`usuario@dominio.com`) como identificadores `@getidiomas` (`nombreapellido@getidiomas`).
- `generate_unique_username(db: AsyncSession, *, full_name: str, first_name: str | None = None, exclude_user_id: uuid.UUID | None = None) -> str`:
  - Consulta coincidencias `username ILIKE '<base>%@getidiomas'` (excluyendo `exclude_user_id` si aplica).
  - Devuelve `<base>@getidiomas` si está libre; si no, prueba `<base>2@getidiomas`, `<base>3@getidiomas`, ... hasta encontrar uno libre.

---

## 3. Fase 2 (`AUTH-BE-02`) — Autenticación Dual, Alta de Usuarios y Servicio de Email

### 3.1. Login por `username` o `email` (`backend/app/schemas/auth.py` y `backend/app/api/v1/endpoints/auth.py`)
- **`AuthenticatedUserSchema`:** añadir `username: str | None = None`.
- **`LoginRequest`:**
  - Mantener el campo `email` (y/o aceptar `identifier` como alias opcional para no romper clientes existentes) cambiando su validación de `EMAIL_PATTERN` estricto a `normalize_login_identifier()` que valide:
    - Formato email tradicional (`^[^@\s]+@[^@\s]+\.[^@\s]+$`), **o**
    - Formato usuario institucional (`^[a-z0-9._-]+@getidiomas$`).
- **`POST /api/v1/auth/login`:**
  - Cambiar la consulta a:
    ```python
    stmt = select(User).where(
        or_(
            and_(User.username.is_not(None), func.lower(User.username) == identifier),
            and_(User.email.is_not(None), func.lower(User.email) == identifier),
        )
    )
    ```
  - Actualizar mensaje de error genérico a: `"Usuario/correo o contraseña incorrectos."` (sin revelar si la cuenta existe).

### 3.2. Servicio de correo de bienvenida (`backend/app/core/welcome_email.py`)
Siguiendo el mismo patrón de [email_delivery.py](file:///home/nahuel/projects/get/project-root/backend/app/homework/email_delivery.py):
- `CredentialsDeliveryResult`:
  - `email_sent: bool`
  - `delivery_channel: Literal["smtp", "smtp_unconfigured", "no_recipient_email", "smtp_error"]`
  - `recipient_email: str | None`
  - `detail: str`
  - `shareable_message: str` *(texto en español listo para copiar y pegar por email/WhatsApp)*
- `WelcomeEmailSender.send_welcome_credentials(...)`:
  - Plantilla clara y personalizada por rol en español (y texto plano compatible con todos los clientes de correo):
    - **Docente / Admin:** URL de acceso (`FRONTEND_PUBLIC_BASE_URL/login`), usuario (`nombreapellido@getidiomas`), contraseña inicial (DNI) y recomendación de cambiarla tras el primer acceso.
    - **Padre / Familia:** URL de acceso (`/login`), usuario (`nombreapellido@getidiomas`), contraseña inicial (`nombre+apellido` del hijo), nombre(s) de hijo(s) vinculados y código(s) rápido(s) del hijo para `/login/codigo`.
    - **Estudiante:** URL de acceso rápido (`/login/codigo`) con su código + URL de acceso estándar (`/login`) con su usuario (`nombreapellido@getidiomas`) y contraseña inicial. Si se envía al correo del padre (porque el alumno no tiene email propio), el asunto y el saludo se dirigen a la familia indicando que son las credenciales de acceso de su hijo/a.
  - Usa `settings.SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` con timeout controlado (`timeout=10`) y captura de errores para nunca abortar la creación del usuario.

### 3.3. Actualización de `backend/app/schemas/users.py` y `backend/app/api/v1/endpoints/users.py`
- **`AdminUserSchema`:** añadir:
  - `username: str | None = None`
  - `credentials_delivery: CredentialsDeliverySchema | None = None` *(solo poblado en `POST /api/v1/users` y en acciones de reenvío/reset, `None` en `GET /api/v1/users`)*
  - `inline_parent_credentials: InlineParentCredentialsSchema | None = None` *(cuando se crea un alumno + un padre inline en el mismo paso, para mostrar/enviar también las credenciales del padre recién creado)*
- **`AdminUserCreateRequest` y `AdminUserUpdateRequest`:**
  - Añadir campo opcional `username: str | None = None` (si se omite en alta, se autogenera; si se indica, se normaliza y valida unicidad).
  - Añadir flag opcional `send_welcome_email: bool = True` en `AdminUserCreateRequest` para que Dirección pueda desactivar el envío automático en pruebas o altas masivas silenciosas.
- **Lógica en `POST /api/v1/users`:**
  1. Generar (o validar) `username` único para el nuevo usuario.
  2. En `STUDENT`: si `payload.dni` está vacío, usar `student_access_code` como contraseña inicial hasheada (`hash_password(student_access_code)`) en lugar de `STUDENT_CODE_ONLY_HASH`, habilitando ambos métodos de acceso.
  3. Si se crea un **padre inline** (`parent_assignment.create_parent`), generar también su `username` (`nombreapellido@getidiomas`) y enviarle su correo de bienvenida con sus credenciales + código del hijo.
  4. Determinar destinatario del correo del usuario creado:
     - Si tiene `user.email`, enviar ahí.
     - Si es `STUDENT` sin `email` y tiene padre vinculado con email, enviar al correo del padre.
     - Si no hay correo destinatario, devolver `delivery_channel = "no_recipient_email"` con `shareable_message` listo para copiar.
  5. Registrar evento de auditoría (`users.welcome_email_sent` o `users.welcome_email_fallback`) **sin datos sensibles ni contraseñas**.
- **Búsqueda en `GET /api/v1/users`:** añadir `User.username.ilike(pattern)` al filtro `q`.
- **Endpoint opcional `POST /api/v1/users/{user_id}/resend-credentials`:** permite a Dirección reenviar por email el `username` y enlace de acceso (y opcionalmente, si se pasa `reset_password`, restablecer y enviar la nueva clave).

---

## 4. Fase 3 (`AUTH-FE-01`) — Interfaz de Login, Gestión de Usuarios y Tarjeta de Credenciales

### 4.1. Pantalla de Login ([LoginPage.tsx](file:///home/nahuel/projects/get/project-root/frontend/src/features/auth/LoginPage.tsx))
- Cambiar la etiqueta de **`Correo electrónico`** a **`Usuario (@getidiomas) o correo electrónico`**.
- Cambiar el `<input>` de `type="email"` a `type="text"` con `autoComplete="username"` y placeholder `ej. sofianavarro@getidiomas`.
- Actualizar el recuadro informativo superior para explicar brevemente el acceso con `nombreapellido@getidiomas` para familias, docentes y alumnos (manteniendo visible el enlace **`Entrar con código de alumno`** → `/login/codigo`).

### 4.2. Tabla de Usuarios ([UserManagementPage.tsx](file:///home/nahuel/projects/get/project-root/frontend/src/features/users/UserManagementPage.tsx))
- Mostrar el `username` (`sofianavarro@getidiomas`) debajo del nombre del usuario con un botón rápido de **copiar** (igual que el código de alumno), diferenciándolo visualmente del correo real de contacto.
- Actualizar el placeholder del buscador para incluir usuario (`Buscar por nombre, usuario @getidiomas o correo...`).

### 4.3. Formulario de Alta y Modal de Credenciales ([UserModal.tsx](file:///home/nahuel/projects/get/project-root/frontend/src/features/users/UserModal.tsx) + nuevo `UserCredentialsModal.tsx`)
- **En `UserModal.tsx`:**
  - Mostrar vista previa en vivo del `username` sugerido a medida que se escribe el **Nombre completo** (ej. *Usuario sugerido: `sofianavarro@getidiomas`*) con opción de editarlo manualmente si se necesita.
  - Añadir casilla marcada por defecto: **`Enviar credenciales de acceso por correo electrónico`** (cuando haya correo del usuario o del padre).
- **Nuevo `UserCredentialsModal.tsx` (se abre tras crear el usuario):**
  - Muestra en formato limpio y fácil de leer:
    - **Usuario de acceso:** `sofianavarro@getidiomas` (con botón copiar).
    - **Contraseña inicial:** (solo visible en este instante post-creación, con botón copiar).
    - **Código rápido** (si es estudiante).
    - **Estado del correo:** insignia verde (*"Correo enviado a ..."*) o ámbar (*"SMTP no configurado / sin correo — copia el mensaje y envíalo manualmente"*).
    - Si se creó un **padre inline**, muestra una segunda subtarjeta con las credenciales del padre y su estado de envío.
  - Botón principal **`Copiar mensaje completo`** (listo para pegar en WhatsApp o correo).

### 4.4. Actualización de documentación de usuario
Actualizar [MANUAL_ALTA_USUARIOS.md](../guias/MANUAL_ALTA_USUARIOS.md) y las guías rápidas (`GUIA_DIRECCION.md`, `GUIA_DOCENTES.md`, `GUIA_ALUMNOS.md`, `GUIA_FAMILIAS.md`) reflejando el nuevo usuario `nombreapellido@getidiomas` y el envío de credenciales.

---

## 5. Fase 4 (`AUTH-QA-01`) — Plan de Pruebas y Criterios de Aceptación

### Pruebas automatizadas requeridas
1. **Unitarias (`backend/tests/unit/`):**
   - Generación de `username` con tildes, `ñ`, espacios múltiples, nombres compuestos, guiones y homónimos (`sofianavarro@getidiomas`, `sofianavarro2@getidiomas`, `sofianavarro3@getidiomas`).
   - Validación de `normalize_login_identifier` (acepta `nombreapellido@getidiomas` y `real@gmail.com`; rechaza formatos inválidos).
   - Renderizado de plantillas de `WelcomeEmailSender` para los 4 roles y caso estudiante→correo del padre.
2. **Integración (`backend/tests/integration/`):**
   - Alta de docente, padre, estudiante y estudiante+padre inline: verifica `username` único en todos y persistencia separada de `email`.
   - Login exitoso vía `POST /api/v1/auth/login` usando `nombreapellido@getidiomas` **y** usando `email` real.
   - Login de estudiante tanto por `/auth/login` (`username` + código/DNI) como por `/auth/student-login` (solo código).
   - Envío SMTP mockeado: éxito (`email_sent=True`), `SMTP_HOST=""` (`smtp_unconfigured`), error de conexión SMTP (`smtp_error` sin fallar el `201 Created`) y estudiante sin email con padre vinculado (se envía al email del padre).
   - Verificación de seguridad: `GET /api/v1/users` y `audit_logs` nunca filtran contraseñas en texto plano.
3. **Frontend:**
   - `npm run build` (`tsc -b && vite build`) y `npm test` sin errores.
   - Prueba manual end-to-end en entorno local creando docente, estudiante y padre, verificando la tarjeta de credenciales y entrando por `/login` con `nombreapellido@getidiomas`.

### Configuración necesaria en producción para envío real
En `.env` de producción (ver [GUIA_DESPLIEGUE_PRODUCCION.md](../GUIA_DESPLIEGUE_PRODUCCION.md)):
```env
SMTP_HOST=smtp.tu-proveedor.com
SMTP_PORT=587
SMTP_USE_TLS=true
SMTP_USERNAME=notificaciones@getidiomas.com
SMTP_PASSWORD=<clave-app-o-smtp>
SMTP_FROM_EMAIL=no-reply@getidiomas.com
FRONTEND_PUBLIC_BASE_URL=https://app.getidiomas.com
```

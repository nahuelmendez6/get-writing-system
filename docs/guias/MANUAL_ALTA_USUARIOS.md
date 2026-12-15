# Manual Paso a Paso: Alta de Usuarios y Asignación de Cursos — Get Idiomas (Get 10)

> **Dirigido a:** Dirección y Administración (`admin` / `superadmin`).  
> **Alcance:** Alta, vinculación y gestión de **Docentes (Profesores)**, **Estudiantes (Alumnos)** y **Padres / Familias**, contemplando todos los órdenes de trabajo posibles respecto a la creación de **Cursos** y **Perfiles Curriculares**.

---

## 1. Resumen rápido de roles y credenciales iniciales

Antes de comenzar, ten presente cómo accede cada rol a la plataforma:

| Rol | Pantalla de acceso | Dato de acceso | Contraseña inicial | Correo electrónico |
| :--- | :--- | :--- | :--- | :--- |
| **Docente** (`teacher`) | `/login` | Correo electrónico | **DNI** (mín. 4 caracteres, cifrado con `scrypt`) | **Obligatorio** |
| **Administrador** (`admin` / `superadmin`) | `/login` | Correo electrónico | **DNI** (mín. 4 caracteres, cifrado con `scrypt`) | **Obligatorio** |
| **Estudiante** (`student`) | `/login/codigo` (o `/alumno`) | **Código rápido** (ej. `GET3-SOFIA-01`) | No requiere contraseña para entrar por código *(si es Teen y se indica correo, se puede fijar una contraseña opcional, ej. su DNI, para entrar en `/login`)* | Opcional (útil para Teens) |
| **Padre / Familia** (`parent`) | `/login` | Correo electrónico | **Automática:** `nombre+apellido` del primer hijo vinculado, en minúsculas, sin espacios ni tildes (ej. `Sofía Navarro` → `sofianavarro`) | **Obligatorio** |

> **Regla importante de dependencia para Padres:** Para dar de alta una cuenta de **Padre / Familia** es obligatorio que exista al menos un **Estudiante** (o crearlos juntos desde el formulario de alta de alumno), ya que la contraseña inicial familiar se genera automáticamente a partir del nombre y apellido del alumno.

---

## 2. Flujos de trabajo recomendados (Mapa de alternativas)

La plataforma es flexible y permite trabajar en el orden que mejor se adapte a tu secretaría:

| Escenario operativo | Orden recomendado | Sección |
| :--- | :--- | :--- |
| **Arranque de año escolar (orden óptimo)** | 1. Crear Cursos (y currículos) → 2. Alta Docentes → 3. Alta Alumnos + Padres en un solo paso | [Sección 3](#3-alta-de-profesores-docentes), [Sección 4 (Alt. A)](#41-alternativa-a-primero-crear-el-curso-y-luego-dar-de-alta-al-estudiante-recomendada), [Sección 5 (Alt. A)](#51-alternativa-a-alta-conjunta-al-crear-al-estudiante-recomendada) |
| **Inscripción temprana (aún no existen los cursos/horarios)** | 1. Alta Docentes y Alumnos sin curso → 2. Crear Cursos → 3. Asignar desde el curso o editando usuarios | [Sección 3.2](#32-alternativa-b-primero-crear-al-profesor-y-luego-crear-el-curso), [Sección 4.2](#42-alternativa-b-primero-crear-al-estudiante-y-luego-matricularlo-desde-el-curso), [Sección 4.3](#43-alternativa-c-primero-crear-al-estudiante-y-luego-asignar-curso-desde-su-ficha) |
| **Alta de varios hermanos con una sola cuenta familiar** | 1. Crear todos los alumnos → 2. Crear un Padre marcando a todos sus hijos (o vincular al padre existente en el 2º hijo) | [Sección 5.1](#51-alternativa-a-alta-conjunta-al-crear-al-estudiante-recomendada) y [Sección 5.2](#52-alternativa-b-primero-crear-a-los-estudiantes-y-luego-crear-al-padre-de-forma-independiente) |
| **Pre-matrícula para repaso de verano (Summer)** | Crear alumno (o editarlo) seleccionando estado **`Pre-matriculado (acceso a Summer)`** y opcionalmente nivel de repaso | [Sección 4.4](#44-pre-matrícula-y-acceso-a-repaso-de-verano-summer) |

---

## 3. Alta de Profesores (Docentes)

Accede al menú lateral **Administración → `Gestión de Usuarios`** (`/users`) y/o **`Cursos`** (`/courses`).

### 3.1. Alternativa A: Primero crear el curso y luego dar de alta al profesor

Ideal cuando ya tienes definidos los grupos y horarios del periodo académico.

1. **Crear el curso:**
   - Ve a **`Cursos`** (`/courses`) y pulsa **`Nuevo curso`**.
   - Completa **Nombre del curso** (ej. `GET 3 Miércoles 17:40`), **Código del curso** (ej. `GET3-M1740`), **Nivel CEFR** y **Periodo académico**.
   - En **Currículo del curso**, elige:
     - **`Usar perfil existente`** si el currículo ya está cargado en el catálogo, o
     - **`Cargar archivos desde el curso`** si vas a subir los booklets/planificaciones con IA desde el interior del curso recién creado.
   - En **Docente principal (opcional)** deja **`Asignar más adelante`** y pulsa **`Crear curso`** (o **`Crear y cargar archivos`**).
2. **Crear al profesor y asignarle sus cursos en el mismo paso:**
   - Ve a **`Gestión de Usuarios`** (`/users`) y pulsa **`Nuevo usuario`**.
   - Selecciona **Rol institucional:** **`Docente`**.
   - Completa:
     - **Correo electrónico** *(obligatorio)*.
     - **Nombre (pila)** y **Nombre completo**.
     - **DNI (Contraseña inicial)** *(obligatorio, mínimo 4 caracteres)*.
   - En la lista **`Cursos asignados como docente`**, marca las casillas de todos los cursos que impartirá.
   - Pulsa **`Crear usuario`**.
   - El docente ya puede iniciar sesión en `/login` usando su correo y su DNI, y verá inmediatamente sus cursos asignados.

### 3.2. Alternativa B: Primero crear al profesor y luego crear el curso

Ideal cuando incorporas al claustro docente antes de cerrar los horarios de los grupos.

1. **Dar de alta al profesor sin cursos:**
   - Ve a **`Gestión de Usuarios`** (`/users`) → **`Nuevo usuario`**.
   - Selecciona **Rol institucional:** **`Docente`**, completa correo, nombre, nombre completo y **DNI (Contraseña inicial)**.
   - Deja sin marcar la sección de cursos (o si aún no existen cursos, esta sección no aparecerá).
   - Pulsa **`Crear usuario`**.
2. **Asignarlo al crear un curso nuevo:**
   - Ve a **`Cursos`** (`/courses`) → **`Nuevo curso`**.
   - En el desplegable **`Docente principal (opcional)`**, selecciona al profesor recién creado.
   - Pulsa **`Crear curso`**.
3. **Asignarlo a cursos ya existentes (o agregar un segundo docente a un curso):**
   - **Opción 1 (desde el curso):** En **`Cursos`**, abre la tarjeta del curso y pulsa **`Gestionar docentes y alumnos`** (o entra en el curso y pulsa **`Docentes y alumnos`**) → pestaña **`Docentes`** → pulsa **`Asignar`** junto al profesor.
   - **Opción 2 (desde el usuario):** En **`Gestión de Usuarios`**, pulsa el botón **Editar** (`✏️`) del profesor → marca los cursos adicionales en **`Cursos asignados como docente`** → **`Guardar cambios`**.

---

## 4. Alta de Estudiantes (Alumnos)

> **Cómo funciona el código rápido del alumno:**  
> Si dejas el campo **`Código de acceso`** vacío al crear al alumno, el sistema genera automáticamente un código único y fácil de recordar:
> - Si el alumno se crea **ya matriculado en un curso** (ej. código `GET3-M1740`), el código usa el prefijo del curso: **`GET3-SOFIA-01`**.
> - Si el alumno se crea **sin curso**, el código usa el prefijo genérico **`ALU`**: **`ALU-SOFIA-01`**.  
> En cualquier momento podrás copiar el código con un clic desde la tabla de `Gestión de Usuarios` o editarlo desde la ficha del alumno.

### 4.1. Alternativa A: Primero crear el curso y luego dar de alta al estudiante *(Recomendada)*

Es la vía más rápida porque en una sola pantalla matriculas al alumno, generas su código con el prefijo del curso y, si quieres, das de alta o vinculas a su padre/madre.

1. **Asegúrate de que el curso existe** en **`Cursos`** (`/courses`). *(Si aún no existe, créalo primero siguiendo el paso 1 de la sección 3.1; puedes cargar sus booklets/planificación dentro del curso antes o después de matricular alumnos).*
2. Ve a **`Gestión de Usuarios`** (`/users`) y pulsa **`Nuevo usuario`**.
3. Selecciona **Rol institucional:** **`Alumno`**.
4. Completa los datos del estudiante:
   - **Nombre (pila)** *(obligatorio; es el nombre visible en la práctica y en los informes familiares)*.
   - **Nombre completo** *(obligatorio)*.
   - **Correo electrónico** *(opcional; recomendado solo para adolescentes/Teens que vayan a entrar por `/login`)*.
   - **Año académico / Curso escolar** *(opcional, con sugerencias desde Infantil 5 años hasta 2º Bachillerato)*.
   - **Código de acceso:** déjalo vacío para autogenerarlo (`GET3-NOMBRE-01`) o escribe uno personalizado.
   - *(Solo si ingresaste correo electrónico)*: aparecerá **`Contraseña opcional para acceso por email (Teens)`**; introduce su DNI si el alumno entrará también por `/login`.
5. En **`Cursos en los que matricular al alumno`**, marca el/los cursos correspondientes *(si solo existe un curso activo en la academia, ya vendrá preseleccionado)*.
6. Configura las opciones de matrícula que aparecen al marcar al menos un curso:
   - **Estado de matrícula:** **`Activa (curso en marcha)`** o **`Pre-matriculado (acceso a Summer)`**.
   - **Nivel de repaso de Summer (opcional):** deja **`Mismo nivel del curso`** o elige otro perfil curricular si el alumno necesita repasar un nivel distinto en verano.
7. *(Opcional)* Marca **`Asociar cuenta de padre/tutor (opcional)`** para crear o vincular a su familia en este mismo paso *(ver detalle en [Sección 5.1](#51-alternativa-a-alta-conjunta-al-crear-al-estudiante-recomendada))*.
8. Pulsa **`Crear usuario`**.
   - La notificación de confirmación mostrará el **código de acceso del alumno** (y, si creaste un padre inline, la **contraseña inicial del padre**).
   - El alumno queda matriculado con banda pedagógica inicial **`core`** *(privada para docentes y dirección)*.

### 4.2. Alternativa B: Primero crear al estudiante y luego matricularlo desde el curso

Útil cuando haces el registro masivo de alumnos nuevos antes de conformar los grupos definitivos, o cuando quieres armar la lista de un curso viendo a todos los alumnos disponibles juntos.

1. **Crear al estudiante sin curso:**
   - Ve a **`Gestión de Usuarios`** (`/users`) → **`Nuevo usuario`** → Rol **`Alumno`**.
   - Completa Nombre, Nombre completo, Año académico (y opcionalmente correo/padre).
   - Deja **sin marcar** ningún curso (o créalo antes de que existan cursos) y pulsa **`Crear usuario`**.
2. **Crear el curso** en **`Cursos`** (`/courses`) si todavía no existía.
3. **Matricular al estudiante desde el curso:**
   - Ve a **`Cursos`** (`/courses`).
   - En la tarjeta del curso pulsa **`Gestionar docentes y alumnos`** *(o entra al curso pulsando **`Abrir curso y currículo`** y luego en **`Docentes y alumnos`**)*.
   - En la pestaña **`Alumnos`**, busca al estudiante y pulsa **`Matricular`**.
   - El cambio es inmediato y puedes repetir el clic para matricular a todos los alumnos del grupo sin salir de esa ventana.

> **Nota:** Al matricular desde el modal del curso, el alumno entra con estado **`Activa`** y banda **`core`**. Si necesitas cambiarlo a **`Pre-matriculado (Summer)`**, definir un perfil de repaso de verano distinto o actualizar su código de acceso (por ejemplo, de `ALU-SOFIA-01` a `GET3-SOFIA-01`), hazlo editando su ficha en `Gestión de Usuarios` (ver Alternativa C).

### 4.3. Alternativa C: Primero crear al estudiante y luego asignar curso desde su ficha

Útil cuando necesitas inscribir a un alumno ya registrado en uno o varios cursos a la vez, o configurar opciones de Summer.

1. Crea al estudiante sin curso (como en el paso 1 de la Alternativa B).
2. Una vez creado el curso, ve a **`Gestión de Usuarios`** (`/users`).
3. Filtra por **`Alumnos`** o busca por nombre, y pulsa el icono **Editar** (`✏️`) en la fila del alumno.
4. En **`Cursos en los que matricular al alumno`**, marca el/los cursos deseados.
5. Ajusta si corresponde:
   - **Estado de matrícula** (`Activa` o `Pre-matriculado`).
   - **Nivel de repaso de Summer**.
   - **Código de acceso** (si deseas cambiar el prefijo `ALU-` por el del curso).
6. Pulsa **`Guardar cambios`**.

### 4.4. Pre-matrícula y acceso a repaso de verano (Summer)

Para alumnos que aún no inician el curso regular pero deben practicar durante el verano:
1. Al crear o editar al alumno en **`Gestión de Usuarios`**, selecciona el curso del próximo periodo.
2. En **Estado de matrícula**, elige **`Pre-matriculado (acceso a Summer)`**.
3. En **Nivel de repaso de Summer (opcional)**, selecciona el nivel a repasar (por ejemplo, el nivel del curso anterior) o deja **`Mismo nivel del curso`**.
4. En la tabla de usuarios verás el distintivo **`(Summer)`** junto al código del curso.

---

## 5. Alta de Padres / Familias

Las familias acceden en `/login` con su **correo electrónico** y su **contraseña inicial** (generada automáticamente como `nombre+apellido` de su primer hijo vinculado, en minúsculas y sin espacios ni tildes). Desde su portal (`/parent`) pueden ver el progreso y acceder a los deberes de todos sus hijos vinculados.

### 5.1. Alternativa A: Alta conjunta al crear al estudiante *(Recomendada)*

Permite dar de alta al alumno y a su padre/madre (o vincular un padre ya existente) en una sola operación.

1. En **`Gestión de Usuarios`** (`/users`) → **`Nuevo usuario`** → Rol **`Alumno`**, completa los datos del estudiante.
2. Marca la casilla **`Asociar cuenta de padre/tutor (opcional)`**.
3. Elige una de las dos pestañas que aparecen:
   - **`Crear nuevo padre`** *(cuando es el primer hijo de esa familia en la plataforma)*:
     - Completa **Nombre del padre/madre**, **Nombre completo**, **Email del padre/madre** y **Parentesco** (`Madre`, `Padre`, `Tutor`).
     - Al pulsar **`Crear usuario`**, se crean el alumno y la cuenta familiar vinculados. Toma nota de la contraseña inicial que muestra la notificación (ej. si el alumno es `Sofía Navarro`, será `sofianavarro`).
   - **`Vincular existente`** *(cuando el padre/madre ya tiene cuenta por otro hermano)*:
     - Selecciona al padre/madre en el desplegable.
     - Pulsa **`Crear usuario`**. El nuevo alumno queda asociado a la misma cuenta familiar sin cambiar la contraseña actual del padre.

### 5.2. Alternativa B: Primero crear a los estudiantes y luego crear al padre de forma independiente

Muy práctica cuando ya registraste a todos los alumnos (especialmente familias con **dos o más hermanos**) y después creas las cuentas familiares.

1. Asegúrate de haber creado primero a el/los estudiantes en **`Gestión de Usuarios`**.
2. Pulsa **`Nuevo usuario`** y selecciona **Rol institucional:** **`Padre / Familia`**.
3. Completa:
   - **Correo electrónico** *(obligatorio; será su usuario de acceso)*.
   - **Nombre (pila)** y **Nombre completo**.
4. En la lista **`Hijos / estudiantes asociados`**, marca **uno o varios estudiantes** *(obligatorio seleccionar al menos uno)*.
5. Pulsa **`Crear usuario`**.
6. La notificación te confirmará la contraseña inicial generada automáticamente a partir del primer hijo seleccionado (`nombre+apellido` en minúsculas sin espacios ni tildes).

### 5.3. Alternativa C: Vincular, añadir o cambiar relaciones padre–hijo posteriormente

Si creaste al estudiante sin padre y luego creaste (o ya existía) la cuenta familiar, puedes enlazarlos desde cualquiera de los dos perfiles:

- **Desde la ficha del Padre:**
  1. En **`Gestión de Usuarios`**, filtra por **`Familias`** y pulsa **Editar** (`✏️`) en la cuenta del padre/madre.
  2. En **`Hijos / estudiantes asociados`**, marca o desmarca los alumnos correspondientes.
  3. Pulsa **`Guardar cambios`**.
- **Desde la ficha del Estudiante:**
  1. En **`Gestión de Usuarios`**, filtra por **`Alumnos`** y pulsa **Editar** (`✏️`) en la cuenta del estudiante.
  2. En **`Padres / tutores vinculados`**, marca o desmarca las cuentas familiares correspondientes *(un alumno puede tener vinculados tanto a la madre como al padre con correos distintos)*.
  3. Pulsa **`Guardar cambios`**.

---

## 6. Gestión posterior de cuentas (edición, contraseñas y bajas)

Desde **`Gestión de Usuarios`** (`/users`) puedes realizar en cualquier momento:

1. **Copiar código de acceso de un alumno:** haz clic directamente sobre la etiqueta azul del código (ej. `GET3-SOFIA-01`) en la columna *Código / Grado / Familia* para copiarlo al portapapeles.
2. **Restablecer una contraseña:** pulsa **Editar** (`✏️`) sobre cualquier usuario (`Docente`, `Padre`, `Admin` o `Alumno Teen`), escribe la nueva clave en **`Restablecer contraseña (opcional)`** (mínimo 4 caracteres; por política institucional puedes volver a poner su DNI) y pulsa **`Guardar cambios`**.
3. **Desactivar o reactivar una cuenta:**
   - Pulsa el icono **`Desactivar cuenta`** para suspender el acceso inmediatamente sin perder historial académico, matrículas ni registros de deberes.
   - Para rehabilitarla, pulsa **`Reactivar cuenta`** (o edita el usuario y marca **`Cuenta activa`**).
4. **Mover un alumno o docente de curso:**
   - Desde **`Cursos` → `Gestionar docentes y alumnos`**: pulsa **`Quitar` / `Retirar`** en el curso antiguo y **`Matricular` / `Asignar`** en el nuevo.
   - O desde **`Gestión de Usuarios` → Editar usuario**: desmarca el curso antiguo, marca el nuevo y guarda.

---

## 7. Checklist rápido de verificación tras las altas

- [ ] **Docentes:** tienen correo, contraseña inicial (DNI) y sus cursos asignados visibles en la columna *Cursos*.
- [ ] **Cursos:** cada curso activo tiene un **Perfil curricular** vinculado (asignado del catálogo o generado desde los booklets/planificación dentro del propio curso).
- [ ] **Estudiantes:** tienen su **código de acceso** generado, figuran matriculados en su curso correcto y aparecen en **`Cursos` → `Gestionar docentes y alumnos`**.
- [ ] **Familias:** cada padre/madre aparece con sus hijos vinculados en la columna *Código / Grado / Familia* y se les ha comunicado su correo, contraseña inicial y el código rápido de sus hijos.

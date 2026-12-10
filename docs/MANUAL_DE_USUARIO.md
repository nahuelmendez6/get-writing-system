# Manual de Usuario — Get Idiomas (Deberes Inteligentes)

> **Guía completa de uso, flujos de trabajo y funcionalidades para todos los roles de la plataforma.**  
> **Público objetivo:** Dirección / Administración, Docentes, Alumnos y Familias.
>
> **Guías rápidas separadas por rol (listas para compartir):**
> - [Guía para Dirección y Administración](guias/GUIA_DIRECCION.md)
> - [Guía Práctica para Docentes](guias/GUIA_DOCENTES.md)
> - [Guía para Alumnos](guias/GUIA_ALUMNOS.md)
> - [Guía para Familias](guias/GUIA_FAMILIAS.md)

---

## Índice

1. [¿Qué es Get Idiomas — Deberes Inteligentes?](#1-qué-es-get-idiomas--deberes-inteligentes)
2. [Roles y matriz de permisos](#2-roles-y-matriz-de-permisos)
3. [Acceso a la plataforma y gestión de contraseñas](#3-acceso-a-la-plataforma-y-gestión-de-contraseñas)
4. [Flujo semanal completo (de principio a fin)](#4-flujo-semanal-completo-de-principio-a-fin)
5. [Guía para Dirección / Administración (`admin`)](#5-guía-para-dirección--administración-admin)
6. [Guía para Docentes (`teacher`)](#6-guía-para-docentes-teacher)
7. [Guía para Alumnos (`student`)](#7-guía-para-alumnos-student)
8. [Guía para Familias (Informe Semanal)](#8-guía-para-familias-informe-semanal)
9. [Automatizaciones y calendario del sistema](#9-automatizaciones-y-calendario-del-sistema)
10. [Privacidad, seguridad y protección de menores](#10-privacidad-seguridad-y-protección-de-menores)
11. [Anexo: Módulo de Corrección de Writing Cambridge (B1–C2)](#11-anexo-módulo-de-corrección-de-writing-cambridge-b1c2)
12. [Preguntas frecuentes y resolución de problemas (FAQ)](#12-preguntas-frecuentes-y-resolución-de-problemas-faq)

---

## 1. ¿Qué es Get Idiomas — Deberes Inteligentes?

**Get Idiomas — Deberes Inteligentes** es la plataforma educativa de la academia diseñada para convertir lo visto cada semana en clase en **práctica diaria guiada de 10 minutos**, adaptada automáticamente al ritmo de cada alumno mediante Inteligencia Artificial, y con seguimiento transparente para docentes y familias.

### Principios clave de la plataforma
- **Control total del docente:** la IA nunca inventa temario fuera de clase; solo genera ejercicios a partir de los contenidos que el docente marca cada semana en el checklist curricular.
- **Personalización invisible:** cada alumno practica según su banda privada de dificultad (`Support`, `Core` o `Plus`) y su memoria individual de repaso (**Repetición Espaciada — SRS**), sin que alumnos ni familias vean etiquetas ni comparaciones.
- **Entorno 100 % seguro sin chat libre:** los alumnos practican únicamente con **7 tipos de ejercicios interactivos cerrados**, adaptados en inglés británico y validados por filtros pedagógicos y de seguridad infantil.
- **Motivación centrada en el esfuerzo:** no se pierden vidas ni puntos al equivocarse; se premia la constancia diaria de lunes a viernes y el no rendirse tras una pista.

---

## 2. Roles y matriz de permisos

La plataforma distingue **3 roles con cuenta** y **2 accesos directos mediante enlace seguro** (sin necesidad de usuario ni contraseña):

| Rol / Acceso | Etiqueta en pantalla | Ruta inicial | Qué puede hacer |
|---|---|---|---|
| **Dirección / Admin** | `Dirección` | `Deberes IA` (`/homework`) | Gestión total: alta/edición/desactivación de usuarios, restablecimiento de contraseñas, creación de cursos, matriculación de alumnos, asignación de docentes, y todas las funciones docentes. |
| **Docente** | `Docente` | `Deberes IA` (`/homework`) | Ver sus cursos asignados, configurar bandas privadas del aula, completar y publicar el checklist semanal, supervisar la matriz L–V, resolver alertas, consultar la *Vista Espejo*, copiar enlaces de alumnos y revisar/enviar resúmenes familiares. |
| **Alumno (cuenta propia)** | `Alumno` | `Mis Deberes` (`/student/homework`) | Realizar su práctica diaria (lunes a jueves) y su Mini-Quiz del viernes desde su cuenta, ver sus estrellas, racha e insignias. No ve a otros compañeros ni su banda privada. |
| **Alumno (enlace mágico)** | *(Sin cuenta / Primaria)* | `/hw/<enlace>` | Misma experiencia de práctica diaria directamente desde el enlace semanal compartido por el docente o familia, sin iniciar sesión. |
| **Familias** | *(Solo lectura)* | `/family-report/<enlace>` | Consultar desde el móvil el informe semanal en español con el progreso, esfuerzo, fortalezas y una idea de 2 minutos para casa. |

---

## 3. Acceso a la plataforma y gestión de contraseñas

### 3.1. Cómo iniciar sesión
1. Accede a la dirección web de la plataforma (en entorno local: `http://localhost:3000/login`).
2. Introduce tu **Correo electrónico** (por ejemplo, `nombre@getidiomas.com`).
3. Introduce tu **Contraseña**.
   > **Política institucional de primer acceso:** la **contraseña inicial de cada usuario es su DNI**.
4. Pulsa el botón **`Iniciar sesión`**.
5. La plataforma te llevará automáticamente a tu pantalla principal según tu rol (`Deberes IA` para Dirección y Docentes; `Mis Deberes` para Alumnos).

### 3.2. Cerrar sesión
- En la esquina superior derecha de la barra de navegación, pulsa el icono de **`Cerrar sesión`** junto a tu nombre y etiqueta de rol.

### 3.3. Seguridad y restablecimiento de contraseñas
- El DNI utilizado como contraseña inicial se guarda únicamente en formato cifrado seguro (`scrypt`) y nunca es visible en texto plano para nadie, ni siquiera para Dirección.
- **Si un usuario olvida su contraseña o necesita cambiarla:** actualmente debe solicitarlo a **Dirección**, quien puede establecerle una nueva contraseña (o restablecerla a su DNI) desde `Gestión de Usuarios` → `Editar usuario` → `Restablecer contraseña`.
- Si una cuenta es **desactivada** por Dirección, el acceso queda revocado de inmediato, aunque se conserva el historial académico.

---

## 4. Flujo semanal completo (de principio a fin)

El ciclo de trabajo de **Deberes Inteligentes** sigue una secuencia semanal pensada para requerir menos de un minuto de gestión al docente:

```mermaid
flowchart TD
    A["1. Dirección: Crea cursos, usuarios y matrículas"] --> B["2. Docente: Ajusta bandas privadas (Support / Core / Plus)"]
    B --> C["3. Docente: Marca contenidos vistos en clase y publica la semana (Deberes IA)"]
    C --> D["4. Sistema IA: Genera Pack Día 1 y enlace mágico de cada alumno"]
    D --> E["5. Alumnos (Lunes a Jueves): Práctica guiada de 10 min (2 intentos + pista)"]
    E --> F["6. Sistema IA (03:00 Mar–Vie): Pregenera siguientes días con repaso SRS"]
    F --> G["7. Alumnos (Viernes): Mini-Quiz semanal (1 intento, sin pistas)"]
    E --> H["8. Docente (Seguimiento): Alertas Mié 20:00 / Sáb 10:00 y Vista Espejo"]
    G --> I["9. Sistema IA (Domingo 11:00): Borrador de Resumen para Familias"]
    I --> J["10. Docente: Revisa, edita, aprueba y envía por email o copia para WhatsApp"]
    J --> K["11. Familias: Abren informe móvil de solo lectura (confirmación de lectura)"]
```

---

## 5. Guía para Dirección / Administración (`admin`)

El menú lateral de Dirección muestra dos bloques:
- **Deberes Inteligentes:** `Deberes IA` y `Seguimiento Deberes` (mismas funciones que un docente, con visibilidad sobre **todos** los cursos de la academia).
- **Administración:** `Cursos` y `Gestión de Usuarios`.

### 5.1. Gestión de Usuarios (`/users`)
Desde **`Gestión de Usuarios`** se administra todo el ciclo de vida de las cuentas de la academia:

1. **Buscar y filtrar usuarios:**
   - Usa la barra `Buscar por nombre o correo electrónico...` para localizar rápidamente a cualquier persona.
   - Filtra por pestañas de rol: `Todos`, `Alumnos`, `Docentes`, `Admins`.
   - En la tabla verás el nombre completo, correo, rol, cursos asignados, estado (`Activo` / `Inactivo`) y fecha de alta.
2. **Dar de alta un nuevo usuario (`Nuevo usuario`):**
   - Pulsa **`Nuevo usuario`**.
   - Completa:
     - **Nombre (pila)** *(se usa en saludos, prácticas y resúmenes familiares sin apellidos)*.
     - **Nombre completo**.
     - **Correo electrónico**.
     - **Rol institucional:** `Alumno`, `Docente` o `Administrador`.
     - **DNI (Contraseña inicial):** obligatorio (mínimo 4 caracteres). Será su contraseña inicial de acceso.
     - **Fecha de nacimiento (opcional).**
   - Si el rol es `Docente` o `Alumno`, puedes marcar directamente los cursos donde asignarlo o matricularlo (los alumnos se matriculan inicialmente en banda **`core`**).
   - Pulsa **`Crear usuario`**.
3. **Editar usuario o restablecer contraseña:**
   - En la fila del usuario, pulsa el botón **`Editar usuario`**.
   - Puedes modificar datos personales, cambiar su rol, actualizar cursos, activar/desactivar la cuenta (`Cuenta activa`) o introducir una nueva clave en **`Restablecer contraseña (opcional)`**.
   - Pulsa **`Guardar cambios`**.
4. **Desactivar o reactivar cuentas:**
   - Pulsa **`Desactivar cuenta`** para impedir el inicio de sesión sin perder historial ni notas.
   - Si deseas restaurar el acceso, pulsa **`Reactivar cuenta`**.
   - *Protección de seguridad:* un administrador no puede desactivarse ni retirarse el rol de administrador a sí mismo.

### 5.2. Gestión de Cursos (`/courses`)
Desde **`Cursos`** puedes consultar y configurar la oferta académica:

1. **Crear un nuevo curso (`Nuevo curso`):**
   - Pulsa **`Nuevo curso`**.
   - Rellena:
     - **Nombre del curso** (ej. `GET 3 Miércoles 17:40`).
     - **Código del curso** (se sugiere automáticamente un código como `GET3-XXXX`, editable).
     - **Nivel CEFR** (`A1` a `C2`).
     - **Perfil curricular (Deberes IA):** vincula el árbol temático del curso (por ejemplo, `GET_3 — Team Up Now 3 + Cambridge A1 Movers Bridging`).
     - **Periodo académico** (ej. `2026-2027`).
     - **Docente principal (opcional):** puedes asignarlo al momento o más adelante.
   - Pulsa crear para guardar el grupo.
2. **Gestionar docentes y alumnos del curso:**
   - En la tarjeta de cualquier curso, pulsa **`Gestionar docentes y alumnos`**.
   - Alterna entre las pestañas **`Alumnos`** y **`Docentes`**.
   - Usa **`Matricular` / `Quitar`** (alumnos) o **`Asignar` / `Retirar`** (docentes). Los cambios se aplican al instante.
3. **Accesos rápidos desde cada tarjeta de curso:**
   - **`Deberes IA`**: abre el checklist semanal del curso.
   - **`Seguimiento`**: abre el panel de progreso, alertas y familias.

### 5.3. Gestión de Currículos y Booklets (`/curriculum`)
Exclusivo de **Dirección (`admin`)**. Permite dar de alta nuevos niveles o enriquecer currículos existentes a partir de booklets PDF digitales, módulos *Bridging* y guías docentes `.docx`:

1. **Carga asistida con IA (`Cargar Booklet / Planificación con IA`):**
   - Sube de 1 a 10 archivos (`.pdf`, `.docx`, `.txt`, `.md`, máx. 15 MB/archivo y 40 MB totales) indicando el rol de cada documento (`Booklet`, `Bridging`, `Phonics`, `Guía docente`).
   - El sistema redacta automáticamente posibles datos personales (nombres en guías docentes, correos, teléfonos) bajo política **ZDR** y elimina los archivos temporales al concluir la extracción.
2. **Revisión visual antes de publicar:**
   - El panel consulta automáticamente el estado (`En cola` → `Extrayendo y estructurando con IA` → `Listo para revisar`) y muestra advertencias (por ejemplo, páginas de PDF que puedan estar escaneadas).
   - En el editor visual puedes revisar/editar unidades, ítems, vocabulario, estructuras, trampas comunes y andamiaje (`Support` / `Core` / `Plus`), además de una pestaña opcional **`JSON avanzado`**.
   - Los códigos ya publicados en BD se muestran protegidos (**`En BD`**) para preservar la integridad histórica de los partes semanales.
3. **Publicación idempotente e importación/exportación JSON:**
   - Al pulsar **`Publicar currículo en la plataforma`** se muestra el resumen exacto de cambios (`+creados ~actualizados =sin cambios`) antes de guardar en BD sin borrar nunca contenidos previos.
   - Cada perfil ofrece **`Exportar JSON`** y **`Actualizar con nuevos materiales`**, además del botón **`Importar JSON`** con validación `Dry-Run`.

---

## 6. Guía para Docentes (`teacher`)

El docente solo ve y gestiona los **cursos que tiene asignados**. Su menú lateral incluye:
- **`Deberes IA`** (`/homework`): checklist semanal y bandas privadas.
- **`Seguimiento Deberes`** (`/homework/dashboard`): matriz de progreso, alertas, *Vista Espejo*, enlaces semanales y resúmenes familiares.
- **`Mis Cursos`** (`/courses`): consulta rápida de sus grupos asignados y accesos directos.

### 6.1. Configurar bandas privadas de aprendizaje (`Bandas del curso`)
Las bandas permiten adaptar el nivel de ayuda y reto de los ejercicios de IA dentro de un mismo grupo multinivel:

| Banda | Enfoque pedagógico | Características de los ejercicios |
|---|---|---|
| **`Support`** | Refuerzo y máximo andamiaje | Banco de palabras siempre visible con pistas, máximo 3 opciones, frases guiadas, sin escritura libre, ejercicios cortos. |
| **`Core`** *(por defecto)* | Ritmo estándar del nivel | Formato estándar del curso, banco de palabras habitual, hasta 3 opciones, sin escritura libre. |
| **`Plus`** | Reto y mayor autonomía | Hasta 4 opciones, distractores más finos y escritura controlada habilitada en huecos (1–3 palabras). |

**Cómo ajustar las bandas:**
1. En **`Deberes IA`**, selecciona tu curso y pulsa el botón **`Bandas del curso`** (esquina superior derecha).
2. Se abrirá el panel lateral con el aviso destacado: ***"Uso interno docente: esta banda nunca es visible para alumnos ni familias"***.
3. Haz clic en **`Support`**, **`Core`** o **`Plus`** junto a cada alumno. El cambio se guarda automáticamente al instante y se aplicará en los siguientes packs que se generen.

### 6.2. Registrar y publicar los deberes de la semana (`Deberes IA`)
El flujo está optimizado para completarse en **menos de 60 segundos** al terminar la clase:

1. **Selecciona el contexto en la barra superior:**
   - **Curso:** elige tu grupo (se seleccionará automáticamente su nivel curricular).
   - **Semana activa (lunes):** usa los botones **`<` (Semana anterior)**, **`Esta semana`**, **`>` (Semana siguiente)** o el selector de calendario (cualquier día elegido se ajusta automáticamente al lunes de esa semana).
   - Comprueba el estado de la semana junto al título: `Sin iniciar`, `Borrador` o `Publicado`.
2. **Selecciona lo trabajado en clase (columna izquierda):**
   - Usa el **buscador instantáneo** para filtrar por tema, código o vocabulario (por ejemplo: `mustn't`, `BM1`, `shopping`).
   - Filtra por trimestre (**`Todos`**, **`T1`**, **`T2`**, **`T3`**) o por tipo de bloque (**`Todos`**, **`Libro / Booklet`**, **`Bridging`**, **`Phonics`**).
   - Abre las unidades (o usa `Expandir todo` / `Colapsar`) y marca las casillas de los ítems vistos, o pulsa **`Marcar unidad`** para seleccionar todos los de un bloque de golpe.
   - **Indicador de historial:** los contenidos trabajados en semanas anteriores muestran una etiqueta verde **`Ya visto en <semana>`** (al pasar el cursor verás las fechas exactas).
3. **Añade notas opcionales y guarda o publica (columna derecha — `Resumen de la semana`):**
   - Revisa las etiquetas de ítems seleccionados (puedes quitar cualquiera pulsando su `×`).
   - *(Opcional)* Escribe en **`Foco o error frecuente de esta semana`** indicaciones para que la IA refuerce un punto concreto (por ejemplo: *"Insistir en la diferencia entre mustn't y don't have to"*).
   - Pulsa **`Guardar borrador`** si aún quieres terminar de rellenarlo más tarde.
   - Cuando esté listo (mínimo 1 ítem marcado), pulsa **`Publicar deberes de la semana`**.
4. **Confirmación de publicación:**
   - Revisa el resumen en la ventana emergente **`Confirmar publicación semanal`** y vuelve a pulsar **`Publicar deberes de la semana`**.
   - Al instante, el estado pasa a **`Publicado`** y el sistema genera automáticamente el **Pack del Día 1** y el enlace semanal de todos los alumnos activos del curso.
   - *Nota:* incluso tras publicar, puedes ajustar ítems o notas y pulsar **`Guardar cambios`** siempre que quede al menos 1 ítem seleccionado.

### 6.3. Supervisión grupal y alertas (`Seguimiento Deberes`)
En **`Seguimiento Deberes`** (`/homework/dashboard`), selecciona el curso para supervisar la semana publicada:

#### A. Alertas activas (`Alertas activas`)
El sistema detecta automáticamente situaciones que requieren atención docente (en dos cortes semanales: **miércoles a las 20:00** y **sábado a las 10:00**):
- **`Inactividad`** (`inactive_student`):
  - *Miércoles:* el alumno lleva `0` días practicados.
  - *Sábado:* el alumno ha practicado menos de `2` días en la semana (prioridad alta si es `0`).
- **`Alto error`** (`high_error_student`): un alumno acumula más del **60 % de error** en un concepto (con al menos 3 intentos).
- **`Alerta grupal`** (`high_error_group`): más del **40 % del grupo** falla el mismo concepto (*"Recomendado repasar en clase"*).

Para gestionar una alerta ya atendida, pulsa **`Marcar como vista`**.

#### B. Matriz semanal (`Matriz semanal`)
Muestra una tabla con todos los alumnos del curso:
- **Alumno** (con aviso rojo si tiene alertas activas).
- **Banda privada** (`support` / `core` / `plus`).
- **Días `L`, `M`, `X`, `J`**: marca verde si completó la sesión de ese día.
- **`Quiz Viernes`**: porcentaje obtenido (verde si es `≥ 80 %`, ámbar si es menor, `—` si aún no lo ha hecho).
- **`Racha`**: días lectivos consecutivos practicando.
- **Acciones por alumno:**
  - **`Copiar enlace semanal`**: genera o renueva el enlace mágico (`/hw/<token>`) y lo copia al portapapeles para enviarlo fácilmente a la familia o alumno de Primaria.
  - **`Vista Espejo`**: abre el detalle individual completo del alumno.

### 6.4. Vista Espejo del alumno (`Vista Espejo`)
Al hacer clic en el nombre del alumno o en **`Vista Espejo`**, se abre un panel deslizante con transparencia total sobre su práctica:
1. **Indicadores rápidos:** Banda privada, Racha actual, Estrellas totales e Insignias desbloqueadas.
2. **Semáforo de dominio SRS (`Dominio SRS por concepto`):**
   - **Verde (`Dominado`, ≥ 80 %):** concepto consolidado; se espacia su repaso (3, 7, 14 hasta 30 días).
   - **Ámbar (`En progreso`, 50 %–79 %):** en consolidación.
   - **Rojo (`Reforzar`, < 50 %):** el sistema lo reintroducirá automáticamente en los próximos packs diarios.
   - Muestra también errores/intentos e intervalo actual en días.
3. **Packs e intentos exactos de la semana:**
   - Permite ver cada ejercicio exacto que realizó el alumno, su **Intento 1**, si se mostró la **Pista** (destacada en ámbar), su **Intento 2**, la respuesta enviada y el tiempo de respuesta en segundos.

### 6.5. Revisión y envío de resúmenes a familias (`Resúmenes para familias`)
Cada **domingo a las 11:00**, la IA genera un borrador en español cercano para cada alumno (4 bloques breves, pensados para leerse en menos de 40 segundos en el móvil):
1. **`Qué hemos trabajado`**
2. **`Esfuerzo y constancia`**
3. **`Fortalezas y próximos pasos`**
4. **`Idea de 2 minutos en casa`**

**Flujo docente en la pestaña `Resúmenes para familias`:**
1. Revisa el borrador de cada alumno (verás la etiqueta `Borrador`, `Aprobado` o `Enviado`).
2. Pulsa **`Editar antes de aprobar`** si quieres personalizar cualquiera de los 4 bloques y luego haz clic en **`Guardar y aprobar`** *(el borrador original de la IA queda respaldado internamente)*.
3. **Envío por correo electrónico:** escribe el correo en `Email familia (opcional)` y pulsa **`Enviar por email`**. Esto genera el enlace de lectura público (`/family-report/<token>`), lo envía por correo si SMTP está activo y muestra el acceso `Abrir enlace familiar`.
4. **Envío por WhatsApp:** pulsa **`Copiar texto para WhatsApp`** para copiar el mensaje ya formateado con emojis y enlace listo para pegar en el chat familiar.
5. **Confirmación de lectura:** en la cabecera de cada tarjeta verás si la familia ya abrió el informe (`Abierto por la familia (N)`) o si sigue `Sin abrir aún`.

---

## 7. Guía para Alumnos (`student`)

### 7.1. Dos formas de entrar a practicar
1. **Con enlace mágico (habitual en Primaria, GET 1–4):**
   - Solo hay que pulsar el enlace semanal (`/hw/<token>`) compartido por el docente o la familia. No hace falta recordar contraseñas.
   - El enlace es válido durante toda la semana (**entre 7 y 10 días**) y no muestra datos personales en la dirección web.
2. **Con cuenta propia (habitual en Teens / niveles superiores):**
   - Inicia sesión en `/login` con tu correo y contraseña (inicialmente tu **DNI**).
   - Entrarás directamente en **`Mis Deberes`** (`/student/homework`).

La interfaz se adapta automáticamente a la edad del grupo: diseño colorido, botones grandes y táctiles para Primaria, y diseño limpio académico en azul Cambridge para adolescentes.

### 7.2. Cómo funciona una sesión diaria (~10 minutos)
1. **Pantalla de bienvenida:**
   - Verás tu saludo personalizado, tu **Racha actual**, tus **Estrellas totales** y la barra **`Tu semana (Lunes – Viernes)`** (`L`, `M`, `X`, `J`, `V★`).
   - Pulsa **`Empezar mis 10 minutos de hoy`** *(o la duración configurada de tu nivel)*.
   - *Nota:* si el pack aún se está terminando de generar, aparecerá el aviso *"Estamos terminando de preparar tus ejercicios de hoy"* con el botón **`Comprobar de nuevo`**.
2. **Resolución de ejercicios (7 formatos cerrados e interactivos):**
   - **Opción múltiple (`Comprobar respuesta`):** elige la respuesta correcta entre 2 y 4 opciones.
   - **Respuesta de diálogo (`Responder`):** lee el bocadillo del personaje y elige la respuesta natural más adecuada.
   - **Rellenar huecos con banco de palabras (`Comprobar frase`):** toca una palabra del banco para completar la frase (en nivel `Plus` algunos huecos permiten escribir brevemente 1–3 palabras).
   - **Ordenar palabras (`Comprobar orden`):** toca las fichas desordenadas para construir la frase en orden; toca una ficha colocada para quitarla o pulsa `Reiniciar`.
   - **Clasificación en cajas (`Comprobar clasificación`):** asigna cada tarjeta a la `Caja A` o `Caja B`.
   - **Lectura con huecos (`Comprobar lectura`):** lee un texto breve y completa los espacios `[1]`, `[2]` eligiendo opción o escribiendo un máximo de 1–3 palabras (con contador en vivo).
   - **Reconocimiento de sonidos / Phonics (`Comprobar sonido`):** identifica la palabra que corresponde al fonema indicado.
3. **Reglas de intentos y pistas (evaluación instantánea):**
   - **De lunes a jueves (Packs diarios — 7 ejercicios en GET 3):**
     - Tienes **2 intentos** por ejercicio.
     - Si fallas el 1.º intento, aparece una **Pista** útil en color ámbar para ayudarte a intentarlo de nuevo.
     - Si aciertas o agotas el 2.º intento, verás el comentario de refuerzo y la respuesta correcta, y podrás pulsar **`Siguiente ejercicio`**.
   - **Viernes (Mini-Quiz semanal — 10 ejercicios en GET 3):**
     - Repasa el **100 % de los contenidos de la semana**.
     - Tiene **1 solo intento y sin pistas**, para comprobar qué dominas (`≥ 80 %`) y qué conviene repasar.
4. **Pantalla de recompensa final:**
   - Al terminar el último ejercicio, pulsa **`Ver mi recompensa`**.
   - Verás el mensaje **`¡Misión de hoy completada! Vuelve mañana para otros 10 minutos`**, las estrellas ganadas hoy, tu racha actualizada y tus insignias.

### 7.3. Sistema de estrellas, rachas e insignias (sin penalizaciones)
Nunca pierdes estrellas ni vidas al cometer errores:

- **Estrellas:**
  - **`+2 estrellas`** por cada ejercicio acertado.
  - **`+1 estrella`** por cada ejercicio completado aunque haya fallado (se premia el esfuerzo).
  - **`+5 estrellas`** de bono al completar un pack diario (lunes a jueves).
  - **`+10 estrellas`** de bono al completar el Mini-Quiz del viernes.
- **Racha de días lectivos:**
  - Cuenta los días consecutivos practicados de **lunes a viernes**.
  - **Los fines de semana nunca rompen la racha:** si practicas el viernes y vuelves el lunes, tu racha continúa sumando.
- **5 Insignias de constancia:**
  1. **`Primer paso`**: completar tu primer ejercicio o sesión.
  2. **`Sin rendirse`**: acertar un ejercicio en el 2.º intento después de leer la pista.
  3. **`3 días seguidos`**: alcanzar una racha de 3 días lectivos consecutivos.
  4. **`Campeón del viernes`**: completar el Mini-Quiz del viernes.
  5. **`Semana completa`**: completar las 5 sesiones de la semana (de lunes a viernes).

---

## 8. Guía para Familias (Informe Semanal)

Las familias no necesitan crear cuenta ni instalar ninguna aplicación:

1. **Cómo acceder:** abre desde el móvil u ordenador el enlace recibido por correo electrónico o WhatsApp (`/family-report/<enlace>`).
2. **Qué incluye el informe:**
   - **Cabecera de resumen:** nivel, semana, nombre de pila del alumno y 3 indicadores clave: **Días practicados (`X/5`)**, **Racha actual** y **Mini-Quiz (`XX %`)**.
   - **4 bloques en español claro y tono positivo:**
     1. **`Qué hemos trabajado esta semana`**: resumen sencillo de vocabulario y gramática vistos en clase.
     2. **`Esfuerzo y constancia`**: valoración del hábito diario sin comparaciones ni juicios.
     3. **`Fortalezas y próximos pasos`**: qué ya domina y qué reforzará la semana siguiente.
     4. **`Idea de 2 minutos en casa`**: una pequeña actividad cotidiana y divertida para practicar juntos sin necesidad de saber inglés.
3. **Privacidad en el informe:** el informe es de solo lectura, no muestra apellidos ni correo, y **nunca muestra etiquetas de banda interna**.

---

## 9. Automatizaciones y calendario del sistema

La plataforma ejecuta procesos automáticos programados en horario de España (`Europe/Madrid`):

| Cuándo | Proceso automático | Qué ocurre |
|---|---|---|
| **Al publicar la semana** | Generación inicial | Crea los enlaces mágicos y el **Pack del Día 1** para cada alumno del curso. |
| **Martes a Viernes — 03:00** | Pregeneración nocturna | Prepara el pack del día siguiente combinando ~70 % temario semanal + ~30 % repaso SRS (y el viernes, el Mini-Quiz con 100 % temario semanal). |
| **Miércoles — 20:00** | Revisión de alertas (mitad de semana) | Detecta alumnos con 0 días practicados y errores altos individuales o grupales. |
| **Sábado — 10:00** | Revisión de alertas (fin de semana) | Detecta alumnos con menos de 2 días practicados y consolida alertas semanales. |
| **Domingo — 11:00** | Generación de resúmenes familiares | Redacta automáticamente los borradores semanales para que el docente los revise y envíe. |

*Respaldo bajo demanda:* si un alumno abre un día cuyo pack nocturno no estuviera listo todavía, la plataforma lo genera en ese momento automáticamente.

---

## 10. Privacidad, seguridad y protección de menores

Get Idiomas aplica controles estrictos de privacidad (**RGPD** y **LOPDGDD**):

- **Política de Cero Retención de Datos (Zero Data Retention — ZDR):** todas las llamadas a modelos de Inteligencia Artificial envían cabeceras e instrucciones obligatorias para que los datos nunca se almacenen ni se utilicen para entrenar modelos externos.
- **Anonimización automática (PII Sanitization):** antes de comunicarse con la IA, el sistema elimina automáticamente nombres propios, correos, teléfonos, direcciones, centros educativos y números de DNI/NIE.
- **Bandas de aprendizaje estrictamente privadas:** las bandas `Support`, `Core` y `Plus` se filtran estructuralmente en el servidor para que jamás puedan aparecer en el navegador del alumno ni en el informe familiar.
- **Sin chat abierto con IA:** los menores nunca chatean libremente con la IA; toda interacción está limitada a ejercicios cerrados revisados por filtros de seguridad infantil, tono positivo e inglés británico.
- **Protección de menores (LOPDGDD Art. 7):** los menores de 14 años requieren consentimiento verificado de madre, padre o tutor legal; los mayores de 14 años pueden otorgar consentimiento propio conforme a normativa española.
- **Seguridad en enlaces:** los enlaces semanales (`/hw/...`) y los enlaces familiares (`/family-report/...`) usan tokens criptográficos aleatorios que solo se almacenan cifrados (SHA-256) y no contienen ningún dato personal.

---

## 11. Anexo: Módulo de Corrección de Writing Cambridge (B1–C2)

> **Nota de estado actual:** El menú principal de la plataforma está enfocado actualmente en **Deberes Inteligentes**. Además, el proyecto incorpora el motor completo de IA y las vistas desarrolladas para la **Corrección de Redacciones Cambridge (B1, B2 First / FCE, C1 Advanced / CAE y C2)**, listas para su activación en el menú cuando la academia habilite ese flujo.

### Flujo previsto por rol en Corrección de Writing
1. **Docente / Dirección — Creación de tareas:**
   - Configura redacciones indicando nivel CEFR (`B1`–`C2`), formato (`Essay`, `Email`, `Article`, `Review`, `Report`, `Story`, `Proposal`), fecha de entrega y rango de palabras objetivo (por defecto **140–190 palabras en B2 First** y **220–260 en C1 Advanced**).
2. **Alumno (o Docente en su nombre) — Entrega digital o manuscrita:**
   - **Editor virtual:** redacción en línea con contador de palabras en tiempo real y borrador automático.
   - **Entrega manuscrita (foto):** subida de fotografía del examen en papel (JPEG/PNG/WEBP, máx. 15 MB). El sistema elimina los metadatos EXIF de la foto por privacidad y realiza **OCR literal** (transcribe palabra por palabra manteniendo las faltas reales del alumno e ignorando tachones).
3. **Motor de IA — Pre-evaluación académica:**
   - **Rúbrica oficial Cambridge (4 criterios de 0 a 5):** `Content`, `Communicative Achievement`, `Organisation` y `Language` (total sobre **20 puntos**, con conversión institucional automática a **0–10** mediante `(nota/20) × 10` y detección de penalización por longitud si supera un ±10 % del rango).
   - **Clasificación de errores con códigos departamentales:** `[WW]`, `[WT]`, `[WO]`, `[SP]`, `[GR]`, `[INF]`, `[^]`, `[P]`, más aciertos destacados (`✓`).
   - **Feedback pedagógico (Método Sandwich en español):** fortalezas, áreas prioritarias de mejora, 3 consejos accionables y reescrituras sugeridas.
   - **Modelo Banda 5:** versión mejorada manteniendo las ideas originales del alumno.
   - **Detección de texto generado por IA:** calcula la probabilidad de uso de IA (umbral de alerta `≥ 70 %`) con justificación para el docente.
4. **Docente — Mesa de corrección y publicación:**
   - El alumno nunca ve la nota generada por IA hasta que el docente la revisa.
   - El docente puede ver foto y transcripción lado a lado, corregir el OCR si fuera necesario, aceptar o descartar observaciones de la IA, ajustar los deslizadores de los 4 criterios, previsualizar lo que verá el alumno (`Vista Alumno`), **Aprobar** y finalmente **Publicar al Alumno** (o pedir revisión).
5. **Dirección — Control de consumo y presupuesto de IA:**
   - El sistema registra automáticamente tokens y coste estimado por operación (`writing_evaluation`, `homework_pack_generation`, `homework_family_summary`) con topes configurables y alertas preventivas al **80 %** (aviso) y **100 %** (límite alcanzado).

---

## 12. Preguntas frecuentes y resolución de problemas (FAQ)

### Acceso y cuentas
- **¿Cuál es mi contraseña la primera vez que entro?**  
  Tu **DNI** (el registrado por Dirección al dar de alta tu cuenta).
- **He olvidado mi contraseña o mi cuenta dice estar inactiva.**  
  Contacta con **Dirección** de la academia para que restablezca tu contraseña o reactive tu cuenta desde `Gestión de Usuarios`.
- **¿Por qué un alumno no ve la lista de compañeros ni su banda?**  
  Por diseño y privacidad: los alumnos solo acceden a sus propios ejercicios y progreso.

### Deberes diarios (Alumnos y Familias)
- **Al abrir el enlace mágico dice que los ejercicios se están preparando.**  
  Espera unos segundos y pulsa **`Comprobar de nuevo`**. Si acababan de publicarse los deberes o es la primera vez que abres ese día, la IA los está generando en ese instante.
- **El enlace semanal ha caducado o no funciona.**  
  Los enlaces tienen una validez de 7 a 10 días. Pide a tu docente que pulse **`Copiar enlace semanal`** en `Seguimiento Deberes` para enviarte uno actualizado.
- **¿Se pierde la racha el sábado o el domingo?**  
  No. La racha solo cuenta días lectivos (**de lunes a viernes**).
- **En un ejercicio de escribir una palabra, ¿importan las mayúsculas o las contracciones?**  
  No. La corrección automática acepta mayúsculas/minúsculas y equivalencias en inglés británico (por ejemplo, `don't` y `do not`, o `he's got` y `he has got`).

### Gestión docente
- **En `Seguimiento Deberes` aparece "Aún no hay semana publicada en este curso".**  
  Debes ir primero a **`Deberes IA`**, marcar al menos un contenido visto en clase para la semana activa y pulsar **`Publicar deberes de la semana`**.
- **No veo resúmenes familiares en la pestaña `Resúmenes para familias`.**  
  Se generan automáticamente cada **domingo a las 11:00** para los cursos con semana publicada.
- **¿Qué pasa si cambio la banda de un alumno a mitad de semana?**  
  El cambio se guarda al instante y se aplicará en los **siguientes packs** que genere el sistema (sin alterar los días ya completados).

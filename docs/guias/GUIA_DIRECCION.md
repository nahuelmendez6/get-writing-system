# Guía Rápida para Dirección y Administración — Get Idiomas

> **Uso interno de Dirección / Secretaría Académica (`admin`).**  
> Manual operativo para la gestión de cuentas, cursos, matrículas y supervisión general de la plataforma **Deberes Inteligentes**.

---

## 1. Acceso y política de contraseñas

1. Entra en la plataforma (`/login`) con tu **correo electrónico** y tu **contraseña**.
2. **Política institucional de primer acceso:** la **contraseña inicial de cada usuario es su DNI**.
3. Por seguridad, el sistema almacena únicamente un *hash* cifrado (`scrypt`) de la contraseña; el DNI nunca queda visible en texto plano en la plataforma.
4. Para salir de forma segura, pulsa **`Cerrar sesión`** en la esquina superior derecha.

---

## 2. Tu panel de navegación

En el menú lateral dispones de visibilidad completa sobre **todos los cursos** de la academia:

- **Deberes Inteligentes**
  - **`Deberes IA`** (`/homework`): checklist semanal y bandas privadas de cualquier curso.
  - **`Seguimiento Deberes`** (`/homework/dashboard`): supervisión grupal, alertas pedagógicas, enlaces de alumnos y resúmenes familiares.
- **Administración** *(exclusivo de Dirección)*
  - **`Cursos`** (`/courses`): creación de grupos, perfiles curriculares, docentes y matrículas.
  - **`Currículos y Booklets`** (`/curriculum`): carga asistida con IA de booklets PDF/DOCX, revisión visual de borradores e importación/exportación JSON.
  - **`Gestión de Usuarios`** (`/users`): ciclo de vida completo de cuentas y credenciales.

---

## 3. Alta y gestión de usuarios (`Gestión de Usuarios`)

Desde **`Gestión de Usuarios`** (`/users`) puedes buscar por nombre o correo y filtrar por rol (`Todos`, `Alumnos`, `Docentes`, `Admins`).

### 3.1. Dar de alta un nuevo usuario
1. Pulsa **`Nuevo usuario`**.
2. Completa los campos obligatorios:
   - **Nombre (pila):** se mostrará en saludos, prácticas y resúmenes familiares (sin exponer apellidos en informes públicos).
   - **Nombre completo** y **Correo electrónico**.
   - **Rol institucional:** `Alumno`, `Docente` o `Administrador`.
   - **DNI (Contraseña inicial):** mínimo 4 caracteres. Será la clave con la que entrará por primera vez.
   - **Fecha de nacimiento (opcional):** útil para el control de edad y normativa de menores.
3. Marca directamente los cursos donde asignar al docente o matricular al alumno *(los alumnos entran por defecto en banda **`core`**)*.
4. Pulsa **`Crear usuario`**.

### 3.2. Editar datos o restablecer una contraseña
1. En la fila del usuario, pulsa **`Editar usuario`**.
2. Actualiza datos personales, rol, cursos asignados o el estado **`Cuenta activa`**.
3. Si el usuario olvidó su clave, introduce una nueva (o vuelve a poner su DNI) en **`Restablecer contraseña (opcional)`**.
4. Pulsa **`Guardar cambios`**.

### 3.3. Desactivar o reactivar cuentas
- Pulsa **`Desactivar cuenta`** para cortar el acceso de inmediato (bajas temporales o fin de curso). El historial académico se conserva intacto.
- Si el alumno o docente vuelve, pulsa **`Reactivar cuenta`**.
- *Medida de seguridad:* el sistema impide que una cuenta de Dirección se desactive o se retire el rol de administrador a sí misma.

---

## 4. Creación de cursos y matrículas (`Cursos`)

### 4.1. Crear un curso nuevo
1. Accede a **`Cursos`** (`/courses`) y pulsa **`Nuevo curso`**.
2. Completa:
   - **Nombre del curso** (ej. `GET 3 Miércoles 17:40`) y **Código del curso** (ej. `GET3-M1740`).
   - **Nivel CEFR** (`A1` a `C2`).
   - **Perfil curricular (Deberes IA):** selecciona el temario asociado (por ejemplo, `GET_3`). Sin perfil curricular, el curso no tendrá árbol de contenidos para deberes semanales.
   - **Periodo académico** (ej. `2026-2027`).
   - **Docente principal (opcional):** puedes asignarlo en el momento o después.

### 4.2. Asignar docentes y matricular alumnos
1. En la tarjeta del curso, pulsa **`Gestionar docentes y alumnos`**.
2. Usa la pestaña **`Alumnos`** (`Matricular` / `Quitar`) y la pestaña **`Docentes`** (`Asignar` / `Retirar`).
3. Los cambios surten efecto de forma inmediata.

---

## 4B. Carga de Currículos y Booklets con IA (`Currículos y Booklets`)

Desde **`Currículos y Booklets`** (`/curriculum`) puedes incorporar nuevos niveles (por ejemplo `GET 1`, `GET 2`, `GET 4`…) o actualizar niveles existentes a partir de los documentos reales de la academia:

1. **Cargar materiales con IA (`Cargar Booklet / Planificación con IA`):**
   - Arrastra hasta **10 archivos** (`.pdf` digital, `.docx`, `.txt` o `.md`; máx. **15 MB** por archivo y **40 MB** en total) y clasifica cada uno (`Booklet`, `Bridging`, `Phonics`, `Guía docente`, `Programación`).
   - Completa los metadatos del nivel (código, nombre, franja de edad, CEFR y arquetipos permitidos). Si usas **`Actualizar con nuevos materiales`** sobre un nivel existente, el código queda protegido automáticamente.
   - **Privacidad y retención cero:** antes de llamar a la IA se anonimizan posibles nombres de alumnos/docentes en las guías y los archivos temporales se eliminan automáticamente al terminar la extracción.
2. **Revisar y editar el borrador visual:**
   - El panel muestra el progreso en vivo y abre el **Editor visual** con avisos pedagógicos (por ejemplo, páginas de PDF que parezcan escaneadas o posibles americanismos).
   - Puedes ajustar unidades, ítems, vocabulario, trampas comunes y andamiaje (`Support` / `Core` / `Plus`), o usar la pestaña **`JSON avanzado`**.
   - Los códigos ya presentes en la base de datos aparecen bloqueados (**`En BD`**) para no romper partes semanales anteriores.
3. **Publicar e importar/exportar JSON:**
   - Pulsa **`Publicar currículo en la plataforma`** para revisar la vista previa de cambios (`+creados ~actualizados =sin cambios`) y confirmar la carga segura e idempotente.
   - También dispones de **`Exportar JSON`** en cada perfil y **`Importar JSON`** con simulación previa (`Dry-Run`) para mantener sincronización con el equipo técnico.

---

## 5. Supervisión académica y respaldo operativo

Como Dirección puedes entrar en **`Deberes IA`** y **`Seguimiento Deberes`** de cualquier grupo para:
- Verificar si los cursos tienen su semana publicada.
- Cubrir a un docente ausente publicando el checklist semanal, ajustando bandas privadas o enviando los resúmenes familiares del domingo.
- Revisar alertas críticas de inactividad o alto índice de error grupal.

---

## 6. Cumplimiento normativo, privacidad y control de costes IA

- **Protección de menores (RGPD / LOPDGDD Art. 7):** asegúrate de recabar el consentimiento firmado de madre, padre o tutor legal para alumnos **menores de 14 años** (los de 14 años o más pueden consentir por sí mismos).
- **Cero Retención de Datos (ZDR) y anonimización:** la plataforma elimina datos personales (nombres, correos, DNI/NIE, teléfonos, centro) antes de enviar cualquier petición a la IA y exige no retención ni entrenamiento externo.
- **Privacidad de bandas:** `Support`, `Core` y `Plus` son estrictamente internas; nunca llegan al dispositivo del alumno ni a los informes familiares.
- **Control presupuestario de IA:** el backend monitoriza automáticamente tokens y coste estimado por operación (`homework_pack_generation`, `homework_family_summary`, `curriculum_ingestion`, `writing_evaluation`) con alertas automáticas al **80 %** y bloqueo preventivo al **100 %** del presupuesto configurado.

---

## 7. Checklist de arranque de curso para Dirección

- [ ] Dar de alta a todos los docentes (contraseña inicial = DNI).
- [ ] Crear los cursos del periodo académico vinculados a su **Perfil curricular**.
- [ ] Asignar a cada docente sus grupos correspondientes.
- [ ] Dar de alta y matricular a los alumnos (contraseña inicial = DNI).
- [ ] Comunicar a docentes y familias sus respectivas guías rápidas de uso.

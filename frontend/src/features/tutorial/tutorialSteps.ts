import type { UserRole } from '../../types';

export interface TutorialButtonGuide {
  label: string;
  detail: string;
}

export interface TutorialStep {
  id: string;
  chapter: string;
  title: string;
  description: string;
  highlights?: TutorialButtonGuide[];
  tip?: string;
  selector?: string;
  route?: string;
  routeLabel?: string;
  autoNavigate?: boolean;
  requiresSidebar?: boolean;
}

// ---------------------------------------------------------------------------
// Shared Staff Flows (reused cleanly across TEACHER, ADMIN, and SUPERADMIN)
// ---------------------------------------------------------------------------

const STAFF_HOMEWORK_FLOW_STEPS: TutorialStep[] = [
  {
    id: 'staff-hw-nav',
    chapter: '2. Deberes IA (Checklist)',
    title: 'Módulo "Deberes IA": punto de partida semanal o diario',
    description:
      'Desde aquí registras lo trabajado en clase (día a día o la semana completa) para que el sistema genere automáticamente los packs personalizados de cada alumno según su banda pedagógica.',
    highlights: [
      {
        label: 'Seguimiento y Familias',
        detail:
          'Atajo directo al panel de control del curso para revisar progreso, editar ejercicios y enviar resúmenes.',
      },
      {
        label: 'Bandas del curso',
        detail:
          'Abre el panel privado con los niveles internos Support, Core y Plus de cada alumno.',
      },
    ],
    selector: '[data-tour="nav-homework"]',
    route: '/homework',
    routeLabel: 'Abrir Deberes IA',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'staff-hw-bands',
    chapter: '2. Deberes IA (Checklist)',
    title: 'Botón "Bandas del curso" (uso interno privado)',
    description:
      'Asigna a cada alumno su banda pedagógica (Support, Core o Plus). La IA adapta automáticamente la dificultad, las ayudas y los arquetipos de cada pack a esta banda.',
    highlights: [
      {
        label: 'Support / Core / Plus',
        detail:
          'Se guarda al instante con un clic. Cambia el andamiaje sin etiquetar ni mostrar jamás la banda al alumno o la familia.',
      },
    ],
    tip: 'Revisa las bandas al inicio del trimestre o cuando detectes que un alumno necesita más apoyo o mayor reto.',
    selector: '[data-tour="hw-bands-btn"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-selectors',
    chapter: '2. Deberes IA (Checklist)',
    title: 'Selector de Curso, Nivel Curricular y Semana Activa',
    description:
      'Elige el grupo con el que vas a trabajar y la semana objetivo. El calendario ajusta automáticamente cualquier fecha que selecciones al lunes de esa semana.',
    highlights: [
      {
        label: 'Curso / Nivel curricular',
        detail:
          'Al cambiar de curso se carga su perfil curricular asignado y el historial de semanas ya vistas.',
      },
      {
        label: '← / Esta semana / → / Calendario',
        detail:
          'Navega entre semanas pasadas, la semana actual o prepara semanas futuras en borrador.',
      },
    ],
    selector: '[data-tour="hw-selectors"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-scope-bar',
    chapter: '2. Deberes IA (Checklist)',
    title: 'Flexibilidad total: Toda la semana o Día a día (L–V)',
    description:
      'Puedes trabajar exactamente como prefieras: marcar y publicar la semana completa de una vez, o ir marcando y publicando los temas vistos cada día según avanzas en clase.',
    highlights: [
      {
        label: 'Toda la semana',
        detail:
          'Los contenidos marcados aquí aplican a todos los días (L–V) y puedes publicarlos todos juntos con un clic.',
      },
      {
        label: 'Lunes · Martes · Miércoles · Jueves',
        detail:
          'Marca contenidos específicos para cada día y publícalo de forma independiente; los días no publicados quedan bloqueados para el alumno hasta que tú los liberes.',
      },
      {
        label: 'Viernes ★ (Mini-Quiz)',
        detail:
          'Integra automáticamente todos los contenidos trabajados durante la semana para evaluar el dominio real.',
      },
    ],
    tip: 'Incluso si empezaste publicando Lunes y Miércoles sueltos, luego puedes pulsar "Publicar resto de la semana" en cualquier momento.',
    selector: '[data-tour="hw-scope-bar"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-filters',
    chapter: '2. Deberes IA (Checklist)',
    title: 'Buscador instantáneo, Trimestres, Festividades y Summer',
    description:
      'Encuentra cualquier tema en segundos y gestiona tanto el temario regular como planes especiales de Navidad, Pascua o Verano.',
    highlights: [
      {
        label: 'Buscador instantáneo',
        detail:
          'Filtra en tiempo real por título, código (ej. BM1), vocabulario o gramática (ej. mustn\'t).',
      },
      {
        label: 'T1 / T2 / T3 / Summer y tabs anidadas de festividades',
        detail:
          'Cada trimestre agrupa automáticamente sus festividades en subpestañas anidadas específicas (ej. Halloween y Christmas en T1, Carnival y Easter en T2, o cualquier otra festividad detectada en tus archivos). En Summer puedes seleccionar un resumen anual y habilitarlo incluso para alumnos pre-matriculados.',
      },
      {
        label: 'Libro / Bridging / Phonics / Expandir-Colapsar',
        detail:
          'Cada unidad incluye el botón "Marcar unidad" y muestra una etiqueta verde "Ya visto en semana X" para evitar repeticiones accidentales.',
      },
    ],
    selector: '[data-tour="hw-filters"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-summary',
    chapter: '2. Deberes IA (Checklist)',
    title: 'Panel de Resumen, Notas, Publicación y Acceso a Ejercicios',
    description:
      'Desde la columna derecha revisas tu selección, das indicaciones pedagógicas a la IA, guardas borradores y publicas los deberes.',
    highlights: [
      {
        label: 'Foco o nota (semanal o del día)',
        detail:
          'Escribe errores frecuentes observados en clase; la IA tendrá en cuenta esta indicación al crear los ejercicios.',
      },
      {
        label: 'Guardar borrador / Guardar cambios',
        detail:
          'Guarda tu selección y notas sin publicar todavía (o actualiza un parte ya publicado).',
      },
      {
        label: 'Publicar [Día] / Publicar deberes de la semana',
        detail:
          'Abre el resumen de confirmación y dispara la generación automática de los packs personalizados.',
      },
      {
        label: 'Ver y editar ejercicios generados',
        detail:
          'Aparece en cuanto hay al menos un día publicado para saltar directamente a revisar y editar cada pregunta.',
      },
    ],
    selector: '[data-tour="hw-summary-panel"]',
    route: '/homework',
    autoNavigate: true,
  },
];

const STAFF_MONITORING_FLOW_STEPS: TutorialStep[] = [
  {
    id: 'staff-dash-nav',
    chapter: '3. Seguimiento y Edición',
    title: 'Seguimiento Semanal, Ejercicios y Familias',
    description:
      'Este panel centraliza la supervisión del grupo: alertas tempranas, cumplimiento diario, edición de ejercicios generados, Vista Espejo por alumno, resúmenes familiares y mensajería.',
    selector: '[data-tour="nav-homework-dashboard"]',
    route: '/homework/dashboard',
    routeLabel: 'Ir a Seguimiento',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'staff-dash-alerts',
    chapter: '3. Seguimiento y Edición',
    title: 'Alertas Pedagógicas Activas',
    description:
      'El sistema evalúa automáticamente el rendimiento a mitad y final de semana para avisarte de alumnos inactivos o conceptos donde falla más del 40% de la clase.',
    highlights: [
      {
        label: 'Marcar como vista',
        detail:
          'Registra que ya atendiste la alerta y la retira de la bandeja activa manteniendo la trazabilidad.',
      },
    ],
    selector: '[data-tour="dash-alerts"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
  {
    id: 'staff-dash-matrix',
    chapter: '3. Seguimiento y Edición',
    title: 'Pestaña "Matriz semanal" y acciones por alumno',
    description:
      'Visualiza de un vistazo qué días (L–J) completó cada estudiante, su nota en el Quiz del viernes, su racha y su banda privada, con 4 acciones directas por fila:',
    highlights: [
      {
        label: 'Copiar enlace semanal',
        detail:
          'Genera y copia el enlace mágico sin contraseña (/hw/...) para enviarlo a familias o alumnos de primaria.',
      },
      {
        label: 'Mensaje',
        detail:
          'Abre el hilo de comunicación directa con la familia de ese estudiante.',
      },
      {
        label: 'Refuerzo',
        detail:
          'Crea y envía un mini-pack personalizado (1–8 ejercicios) sobre 1 a 5 temas concretos con una nota de ánimo.',
      },
      {
        label: 'Vista Espejo',
        detail:
          'Abre el panel lateral con los ejercicios exactos, intentos 1 y 2, pistas usadas, tiempos (<2s alerta inercia), semáforo SRS y botón para editar ese pack.',
      },
    ],
    selector: '[data-tour="dash-tabs"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
  {
    id: 'staff-dash-packs',
    chapter: '3. Seguimiento y Edición',
    title: 'Pestaña "Ejercicios generados": ver y editar cada pregunta',
    description:
      'Revisa todos los packs creados por la IA filtrando por día (L–V) y banda (Support / Core / Plus). Verás enunciados, opciones con la respuesta correcta marcada, pistas y explicaciones.',
    highlights: [
      {
        label: 'Editar ejercicios',
        detail:
          'Abre el editor visual completo para los 7 tipos de ejercicio (opción múltiple, diálogo, huecos, ordenar palabras, cajas A/B, cloze y phonics). Permite modificar textos, soluciones, reordenar, añadir o quitar preguntas y editar en JSON.',
      },
      {
        label: 'Aplicar a toda la banda del día',
        detail:
          'Al guardar, propaga tu edición en un clic a todos los alumnos de esa misma banda y día que aún no hayan empezado el pack (los completados se protegen automáticamente).',
      },
    ],
    tip: 'También puedes abrir el editor desde la Vista Espejo de un alumno concreto si solo quieres ajustar el pack de ese estudiante.',
    selector: '[data-tour="dash-tab-packs"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
  {
    id: 'staff-dash-families-comms',
    chapter: '3. Seguimiento y Edición',
    title: 'Resúmenes para Familias y Comunicaciones',
    description:
      'Cierra el círculo con las familias cada semana con informes claros en español (sin jerga ni bandas internas) y mensajería privada.',
    highlights: [
      {
        label: 'Resúmenes para familias',
        detail:
          'Edita cualquiera de los 4 bloques, aprueba el informe, envíalo por correo (SMTP), copia el texto listo para WhatsApp o abre el enlace móvil (/family-report) y comprueba cuántas veces lo abrieron.',
      },
      {
        label: 'Comunicaciones',
        detail:
          'Chat bidireccional organizado por curso y alumno para resolver dudas con padres/tutores sin compartir teléfonos personales.',
      },
    ],
    selector: '[data-tour="dash-tab-families"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
];

const STAFF_CURRICULUM_FLOW_STEPS: TutorialStep[] = [
  {
    id: 'staff-curr-nav',
    chapter: '4. Currículos y Booklets',
    title: 'Catálogo de Currículos y Booklets (Admin y Docentes)',
    description:
      'Tanto Dirección como el profesorado pueden subir planificaciones, booklets, módulos Bridging y guías docentes para construir o actualizar currículos con IA, e incluso editarlos a mano tras publicarlos.',
    selector: '[data-tour="nav-curriculum"]',
    route: '/curriculum',
    routeLabel: 'Abrir Currículos',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'staff-curr-actions',
    chapter: '4. Currículos y Booklets',
    title: 'Subir archivos con IA o Importar JSON',
    description:
      'Dos caminos rápidos para incorporar un nuevo temario o ampliar uno existente:',
    highlights: [
      {
        label: 'Cargar Booklet / Planificación con IA',
        detail:
          'Sube de 1 a 10 archivos (.pdf, .docx, .txt, .md). La IA extrae unidades, ítems, vocabulario, trampas y scaffolding bajo privacidad ZDR (los archivos temporales se borran al terminar) y te abre un borrador editable antes de publicar.',
      },
      {
        label: 'Importar JSON',
        detail:
          'Carga un archivo JSON validando primero con "Dry-Run" (vista previa de cambios) antes de guardar en la base de datos.',
      },
    ],
    selector: '[data-tour="curr-actions"]',
    route: '/curriculum',
    autoNavigate: true,
  },
  {
    id: 'staff-curr-profiles',
    chapter: '4. Currículos y Booklets',
    title: 'Editar a mano un currículo ya publicado',
    description:
      'Cada perfil curricular publicado cuenta con tres botones de gestión directa:',
    highlights: [
      {
        label: 'Editar a mano',
        detail:
          'Abre el editor visual (y JSON avanzado) para modificar configuración del perfil, añadir/reordenar/editar unidades, ítems, vocabulario, estructuras, errores frecuentes y scaffolding. Los ítems con historial se muestran con candado "En uso" (editables, pero protegidos contra borrado).',
      },
      {
        label: 'Actualizar con archivos (IA)',
        detail:
          'Sube nuevos documentos para enriquecer el currículo preservando los códigos ya existentes.',
      },
      {
        label: 'Exportar JSON',
        detail:
          'Descarga el temario completo en formato estructurado para respaldo o reutilización.',
      },
    ],
    selector: '[data-tour="curr-profiles"]',
    route: '/curriculum',
    autoNavigate: true,
  },
  {
    id: 'staff-curr-jobs',
    chapter: '4. Currículos y Booklets',
    title: 'Importaciones recientes y revisión de borradores',
    description:
      'Aquí queda el historial de todas las cargas con IA para retomar cualquier borrador en cualquier momento.',
    highlights: [
      {
        label: 'Ver progreso / Revisar borrador / Ver detalle',
        detail:
          'Sigue el procesamiento en tiempo real, corrige unidades o ítems en el editor visual del borrador y pulsa "Publicar currículo en la plataforma" cuando esté listo.',
      },
    ],
    selector: '[data-tour="curr-jobs"]',
    route: '/curriculum',
    autoNavigate: true,
  },
];

// ---------------------------------------------------------------------------
// TEACHER Steps (Complete End-to-End Flow)
// ---------------------------------------------------------------------------

const TEACHER_STEPS: TutorialStep[] = [
  {
    id: 'teacher-welcome',
    chapter: '1. Flujo general',
    title: '¡Bienvenido/a a Get Idiomas (Get 10)!',
    description:
      'Esta guía interactiva recorre todas las pantallas y botones que usarás como docente. El flujo completo es muy sencillo:',
    highlights: [
      {
        label: 'Paso 1 · Currículo y Curso',
        detail:
          'Asegúrate de que tu curso tiene currículo asignado (puedes subir archivos con IA o editarlo a mano).',
      },
      {
        label: 'Paso 2 · Deberes IA (Día o Semana)',
        detail:
          'Marca los temas vistos en clase (por días sueltos o semana completa) y pulsa Publicar.',
      },
      {
        label: 'Paso 3 · Revisar / Editar ejercicios',
        detail:
          'Revisa las preguntas generadas por la IA y ajústalas si lo deseas antes de que las hagan los alumnos.',
      },
      {
        label: 'Paso 4 · Seguimiento y Familias',
        detail:
          'Atiende alertas, abre la Vista Espejo, envía refuerzos y comparte resúmenes semanales con las familias.',
      },
    ],
    tip: 'El tutorial navegará automáticamente por cada pantalla. Usa las flechas ← / → o el botón "Índice" arriba para saltar a cualquier sección.',
  },
  ...STAFF_HOMEWORK_FLOW_STEPS,
  ...STAFF_MONITORING_FLOW_STEPS,
  ...STAFF_CURRICULUM_FLOW_STEPS,
  {
    id: 'teacher-courses',
    chapter: '5. Mis Cursos',
    title: 'Mis Cursos y espacio de materiales del grupo',
    description:
      'Consulta todos los grupos asignados a tu cuenta. Al hacer clic en un curso accedes a su ficha completa:',
    highlights: [
      {
        label: 'Subir planificación / Editar a mano / Vincular perfil',
        detail:
          'Puedes subir booklets directamente desde el curso (se vinculan automáticamente al publicar), cambiar el perfil asignado o editarlo a mano.',
      },
      {
        label: 'Accesos rápidos y listado',
        detail:
          'Consulta el listado de docentes y alumnos matriculados y salta en un clic a "Deberes IA" o "Seguimiento".',
      },
    ],
    selector: '[data-tour="courses-header"]',
    route: '/courses',
    routeLabel: 'Abrir Mis Cursos',
    autoNavigate: true,
  },
  {
    id: 'teacher-feedback',
    chapter: '6. Soporte y Ayuda',
    title: 'Botón "Reportar bug / Sugerencia"',
    description:
      'Si encuentras cualquier fallo o tienes una idea para mejorar el aula digital, pulsa este botón en la barra superior para enviar un aviso privado directo al responsable técnico.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'teacher-help',
    chapter: '6. Soporte y Ayuda',
    title: '¡Todo listo! Tutorial siempre disponible',
    description:
      'Cuando necesites repasar cualquier botón o flujo, pulsa "Tutorial" en la barra superior y usa el botón "Índice" para ir directo al capítulo que busques.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// ADMIN Steps (Full Staff Flow + Users & Courses Administration)
// ---------------------------------------------------------------------------

const ADMIN_STEPS: TutorialStep[] = [
  {
    id: 'admin-welcome',
    chapter: '1. Flujo general',
    title: '¡Bienvenido/a al Panel de Dirección!',
    description:
      'Recorreremos paso a paso todos los módulos, botones y flujos de la plataforma para dirección y coordinación académica:',
    highlights: [
      {
        label: '1 · Usuarios y Cursos',
        detail:
          'Crea cuentas (docentes, alumnos, familias), abre cursos y gestiona matrículas.',
      },
      {
        label: '2 · Currículos y Booklets',
        detail:
          'Sube planificaciones/PDFs con IA, revisa borradores y edita a mano cualquier currículo publicado.',
      },
      {
        label: '3 · Deberes IA y Ejercicios',
        detail:
          'Publica temas por día o por semana completa y revisa/edita los ejercicios generados.',
      },
      {
        label: '4 · Seguimiento y Familias',
        detail:
          'Supervisa alertas, Vista Espejo, informes semanales y comunicaciones.',
      },
    ],
    tip: 'Puedes usar el botón "Índice" en la esquina superior del tutorial para saltar directamente a cualquier bloque.',
  },
  {
    id: 'admin-users-nav',
    chapter: '2. Usuarios y Credenciales',
    title: 'Gestión de Usuarios: alta y política de accesos',
    description:
      'Crea, edita, desactiva o restablece credenciales de todos los perfiles de la academia desde un único panel.',
    highlights: [
      {
        label: 'Nuevo usuario',
        detail:
          'Da de alta Alumnos (con código rápido automático tipo GET3-NOMBRE-01 y vinculación con familia), Familias, Docentes o Administradores. Si dejas la contraseña vacía, se genera automáticamente y se envía por email.',
      },
    ],
    selector: '[data-tour="users-create-btn"]',
    route: '/users',
    routeLabel: 'Ir a Usuarios',
    autoNavigate: true,
  },
  {
    id: 'admin-users-filters',
    chapter: '2. Usuarios y Credenciales',
    title: 'Política de credenciales, búsqueda y filtros por rol',
    description:
      'Localiza cualquier cuenta al instante y gestiona sus acciones en la tabla (editar datos, vincular hijos a padres, reenviar/copiar credenciales o activar/desactivar acceso).',
    highlights: [
      {
        label: 'Buscador y píldoras de rol',
        detail:
          'Filtra por Todos, Alumnos, Familias, Docentes o Admins para auditar listados rápidamente.',
      },
    ],
    selector: '[data-tour="users-filters"]',
    route: '/users',
    autoNavigate: true,
  },
  {
    id: 'admin-courses',
    chapter: '3. Cursos y Matrículas',
    title: 'Gestión de Cursos: creación, docentes y alumnos',
    description:
      'Organiza los grupos académicos de la academia y vincula cada grupo con su currículo, profesorado y alumnado.',
    highlights: [
      {
        label: 'Nuevo curso',
        detail:
          'Crea un grupo eligiendo un perfil curricular ya existente o "Cargar archivos desde el curso" para subir sus booklets al instante.',
      },
      {
        label: 'Dentro de cada curso (/courses/:id)',
        detail:
          'Pulsa "Docentes y alumnos" para asignar profesores y matricular estudiantes (activos o pre-matriculados para Summer), o gestiona directamente el currículo del curso.',
      },
      {
        label: 'Filtro Activos / Inactivos',
        detail:
          'Deshabilita cursos antiguos sin perder su historial de notas, logs ni ejercicios.',
      },
    ],
    selector: '[data-tour="courses-header"]',
    route: '/courses',
    routeLabel: 'Ir a Cursos',
    autoNavigate: true,
  },
  ...STAFF_CURRICULUM_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '4. Currículos y Booklets',
  })),
  ...STAFF_HOMEWORK_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '5. Deberes IA (Checklist)',
  })),
  ...STAFF_MONITORING_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '6. Seguimiento y Edición',
  })),
  {
    id: 'admin-feedback',
    chapter: '7. Soporte y Ayuda',
    title: 'Canal privado de Bugs y Sugerencias',
    description:
      'Envía cualquier incidencia técnica o propuesta de mejora directamente al SuperAdmin desde este botón en la barra superior.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'admin-help',
    chapter: '7. Soporte y Ayuda',
    title: 'Tutorial siempre a mano',
    description:
      'Relanza esta guía exhaustiva cuando lo necesites pulsando "Tutorial" arriba. Usa el botón "Índice" para ir directo a cualquier módulo.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// SUPERADMIN Steps (Backoffice + Full Administration & Academic Flow)
// ---------------------------------------------------------------------------

const SUPERADMIN_STEPS: TutorialStep[] = [
  {
    id: 'sa-welcome',
    chapter: '1. Entorno SuperAdmin',
    title: 'Bienvenido/a al entorno SuperAdmin',
    description:
      'Dispones de control total del sistema: observabilidad, costes IA, bandeja privada de bugs/sugerencias y todas las herramientas académicas de Dirección y Docentes.',
    tip: 'Usa "Índice" en la parte superior para saltar directamente a cualquier bloque técnico o académico.',
  },
  {
    id: 'sa-bo-quick',
    chapter: '1. Entorno SuperAdmin',
    title: 'Panel de Control: accesos rápidos y estado de salud',
    description:
      'La cabecera muestra el estado global de la infraestructura (PostgreSQL, Redis, AI Service, Celery) y accesos directos a la gestión académica.',
    highlights: [
      {
        label: 'Actualizar',
        detail:
          'Refresca en tiempo real salud de servicios, métricas de consumo IA, tareas Celery y auditoría.',
      },
      {
        label: 'Usuarios · Cursos · Currículos',
        detail:
          'Saltos directos a los módulos de administración sin pasar por el menú lateral.',
      },
    ],
    selector: '[data-tour="bo-quick-actions"]',
    route: '/backoffice',
    routeLabel: 'Abrir Panel de Control',
    autoNavigate: true,
  },
  {
    id: 'sa-bo-tabs',
    chapter: '1. Entorno SuperAdmin',
    title: 'Las 5 pestañas operativas del Panel de Control',
    description:
      'Cada pestaña cubre un pilar técnico y operativo de la plataforma:',
    highlights: [
      {
        label: 'Dashboard & Salud',
        detail:
          'KPIs de usuarios/cursos activos, latencias de servicios y estado de base de datos, Redis y AI Service.',
      },
      {
        label: 'Bugs y Sugerencias',
        detail:
          'Bandeja exclusiva de SuperAdmin donde recibes y gestionas los reportes enviados por docentes y admins.',
      },
      {
        label: 'Consumo IA & Costes',
        detail:
          'Trazabilidad de tokens/coste en USD y EUR, alertas de gasto y formulario para configurar presupuestos diarios o mensuales.',
      },
      {
        label: 'Logs y Auditoría · Tareas Celery & Ops',
        detail:
          'Buscador de eventos de auditoría por nivel/categoría, cola de tareas asíncronas y enlaces directos a Dozzle y Flower.',
      },
    ],
    selector: '[data-tour="bo-tabs"]',
    route: '/backoffice',
    autoNavigate: true,
  },
  {
    id: 'sa-users',
    chapter: '2. Usuarios y Cursos',
    title: 'Gestión de Usuarios (incluyendo SuperAdmin y Admins)',
    description:
      'Da de alta cuentas de cualquier rol, gestiona contraseñas automáticas por correo, vincula familias con alumnos y habilita/deshabilita accesos.',
    selector: '[data-tour="users-create-btn"]',
    route: '/users',
    routeLabel: 'Ir a Usuarios',
    autoNavigate: true,
  },
  {
    id: 'sa-courses',
    chapter: '2. Usuarios y Cursos',
    title: 'Cursos, Matrículas y Currículos por Curso',
    description:
      'Crea cursos, asigna docentes y alumnos y gestiona la carga o edición del currículo directamente desde la ficha del grupo.',
    selector: '[data-tour="courses-header"]',
    route: '/courses',
    routeLabel: 'Ir a Cursos',
    autoNavigate: true,
  },
  ...STAFF_CURRICULUM_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '3. Currículos y Booklets',
  })),
  ...STAFF_HOMEWORK_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '4. Deberes IA (Checklist)',
  })),
  ...STAFF_MONITORING_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '5. Seguimiento y Edición',
  })),
  {
    id: 'sa-feedback-btn',
    chapter: '6. Soporte y Ayuda',
    title: 'Botón rápido de reporte y Tutorial',
    description:
      'Este botón es el que ven docentes y admins para enviarte incidencias. Desde "Tutorial" puedes relanzar esta guía completa en cualquier momento.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// PARENT Steps (Exhaustive Family Flow)
// ---------------------------------------------------------------------------

const PARENT_STEPS: TutorialStep[] = [
  {
    id: 'parent-welcome',
    chapter: '1. Bienvenida',
    title: '¡Bienvenidos al Área de Familias de Get Idiomas!',
    description:
      'Desde este portal podréis acompañar la práctica diaria de inglés de vuestros hijos en pocos minutos, sin contraseñas complicadas y con comunicación directa con su profesor.',
    highlights: [
      {
        label: 'Práctica en 1 clic',
        detail:
          'Abrid directamente la sesión de deberes del día para que vuestro hijo/a practique en móvil, tablet u ordenador.',
      },
      {
        label: 'Resúmenes en español',
        detail:
          'Cada semana recibiréis un resumen claro de qué se trabajó, cómo fue la constancia y un consejo de 2 minutos para casa.',
      },
    ],
  },
  {
    id: 'parent-tabs',
    chapter: '2. Panel Familiar',
    title: 'Las dos secciones principales de tu portal',
    description:
      'Cambia fácilmente entre el progreso de tus hijos y los mensajes con su docente:',
    highlights: [
      {
        label: 'Hijos, Deberes y Resúmenes',
        detail:
          'Si tienes varios hijos vinculados, podrás alternar entre ellos, ver su racha y estrellas, pulsar "Abrir deberes de hoy" y leer sus resúmenes semanales.',
      },
      {
        label: 'Mensajes con el profesor',
        detail:
          'Bandeja privada bidireccional para recibir avisos del docente y responderle directamente.',
      },
    ],
    selector: '[data-tour="parent-tabs"]',
    route: '/parent',
    routeLabel: 'Ir a Área de Familias',
    autoNavigate: true,
  },
  {
    id: 'parent-portal-nav',
    chapter: '2. Panel Familiar',
    title: 'Acceso rápido desde el menú lateral',
    description:
      'Siempre que abras los deberes de tu hijo/a, podrás volver al panel familiar desde "Mis Hijos y Deberes" en el menú lateral.',
    selector: '[data-tour="nav-parent"]',
    route: '/parent',
    requiresSidebar: true,
  },
  {
    id: 'parent-help',
    chapter: '3. Ayuda',
    title: 'Guía siempre disponible',
    description:
      'Si necesitáis repasar cómo funciona cualquier opción del portal familiar, pulsad el botón "Tutorial" en la barra superior.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// STUDENT Steps (Friendly, Clear Student Flow)
// ---------------------------------------------------------------------------

const STUDENT_STEPS: TutorialStep[] = [
  {
    id: 'student-welcome',
    chapter: '1. ¡A practicar!',
    title: '¡Hola! Bienvenido/a a tus Deberes de Inglés',
    description:
      'Cada semana tu profe preparará misiones cortas de unos 10 minutos para practicar exactamente lo que viste en clase. ¡Cuanto más practiques, más estrellas e insignias consigues!',
    highlights: [
      {
        label: 'Misiones diarias (Lunes a Jueves)',
        detail:
          'Retos interactivos variados: elegir opción, completar frases, ordenar palabras, diálogos y clasificación.',
      },
      {
        label: 'Mini-Quiz del Viernes ★',
        detail:
          'Un repaso final divertido de toda la semana para ver todo lo que ya dominas.',
      },
    ],
  },
  {
    id: 'student-homework-flow',
    chapter: '2. Cómo funcionan los ejercicios',
    title: 'Barra semanal, 2 intentos y pistas de ayuda',
    description:
      'En "Mis Deberes" verás los días de la semana (L, M, X, J, V★), tus estrellas, tu racha y tus actividades pendientes.',
    highlights: [
      {
        label: 'Días de la semana (L–V)',
        detail:
          'Los días en verde ya están completados; los pendientes anteriores muestran "Hacer" por si quieres ponerte al día; los días aún no publicados por tu profe aparecerán bloqueados hasta que toquen.',
      },
      {
        label: '2 intentos + Pista inteligente',
        detail:
          'Si fallas a la primera, ¡no pasa nada! Aparecerá una pista para ayudarte a acertar en el segundo intento. Si vuelve a fallar, verás la explicación para aprenderlo.',
      },
      {
        label: 'Refuerzos y Especiales',
        detail:
          'Si tu profe te envía un refuerzo extra o activa actividades de Christmas, Easter o Summer, aparecerán justo en tu pantalla principal.',
      },
    ],
    selector: '[data-tour="nav-student-homework"]',
    route: '/student/homework',
    routeLabel: 'Ir a Mis Deberes',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'student-help',
    chapter: '3. Ayuda',
    title: '¿Dudas? Vuelve a ver esta guía cuando quieras',
    description:
      'Pulsa el botón "Tutorial" en la parte superior siempre que quieras recordar cómo funcionan las misiones. ¡Mucho ánimo!',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

export function getTutorialStepsForRole(role: UserRole): TutorialStep[] {
  switch (role) {
    case 'superadmin':
      return SUPERADMIN_STEPS;
    case 'admin':
      return ADMIN_STEPS;
    case 'teacher':
      return TEACHER_STEPS;
    case 'parent':
      return PARENT_STEPS;
    case 'student':
    default:
      return STUDENT_STEPS;
  }
}

export function getTutorialStorageKey(userId: string, role: UserRole): string {
  return `get_idiomas_tutorial_seen_v1:${userId}:${role}`;
}

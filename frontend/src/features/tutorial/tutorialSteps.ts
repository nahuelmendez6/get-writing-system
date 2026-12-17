import type { UserRole } from '../../types';

export interface TutorialStep {
  id: string;
  title: string;
  description: string;
  tip?: string;
  selector?: string;
  route?: string;
  routeLabel?: string;
  requiresSidebar?: boolean;
}

const TEACHER_STEPS: TutorialStep[] = [
  {
    id: 'teacher-welcome',
    title: '¡Bienvenido/a a Get Idiomas (Get 10)!',
    description:
      'Este recorrido rápido te muestra cómo publicar deberes semanales con IA, seguir el progreso de tu clase y comunicarte con las familias.',
    tip: 'Puedes avanzar con las flechas del teclado (← / →) o cerrar con Esc en cualquier momento.',
  },
  {
    id: 'teacher-homework',
    title: 'Deberes IA: Checklist semanal de clase',
    description:
      'Marca los contenidos que has trabajado esta semana en tu grupo y publica el parte. La IA generará automáticamente packs diarios personalizados y el Friday Quiz.',
    tip: 'También puedes asignar refuerzos rápidos y revisar las bandas privadas de cada alumno.',
    selector: '[data-tour="nav-homework"]',
    route: '/homework',
    routeLabel: 'Ir a Deberes IA',
    requiresSidebar: true,
  },
  {
    id: 'teacher-dashboard',
    title: 'Seguimiento, Alertas y Familias',
    description:
      'Supervisa qué alumnos han completado sus sesiones, atiende alertas tempranas, revisa/envía los resúmenes semanales familiares y usa el chat bidireccional con padres.',
    selector: '[data-tour="nav-homework-dashboard"]',
    route: '/homework/dashboard',
    routeLabel: 'Ir a Seguimiento',
    requiresSidebar: true,
  },
  {
    id: 'teacher-courses',
    title: 'Mis Cursos y Alumnos',
    description:
      'Consulta tus grupos asignados, el perfil curricular vinculado y el listado de estudiantes matriculados en cada clase.',
    selector: '[data-tour="nav-courses"]',
    route: '/courses',
    routeLabel: 'Ver Mis Cursos',
    requiresSidebar: true,
  },
  {
    id: 'teacher-feedback',
    title: 'Reportar bugs o sugerencias',
    description:
      '¿Detectaste algún fallo o tienes una idea para mejorar la plataforma? Usa este botón para enviar un reporte privado directamente al responsable técnico.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'teacher-help',
    title: '¡Todo listo para empezar!',
    description:
      'Puedes volver a abrir este tutorial interactivo cuando lo necesites pulsando el botón "Tutorial" en la barra superior.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

const ADMIN_STEPS: TutorialStep[] = [
  {
    id: 'admin-welcome',
    title: '¡Bienvenido/a al Panel de Dirección!',
    description:
      'Te mostramos en menos de un minuto las áreas clave para gestionar usuarios, cursos, currículos y el seguimiento de Deberes IA.',
    tip: 'Usa Siguiente o las flechas ← / → para recorrer cada módulo.',
  },
  {
    id: 'admin-users',
    title: 'Gestión de Usuarios y Credenciales',
    description:
      'Da de alta docentes, administradores, alumnos (con código rápido automático) y familias. Si dejas la contraseña vacía, el sistema genera una segura y la envía por correo.',
    selector: '[data-tour="nav-users"]',
    route: '/users',
    routeLabel: 'Ir a Usuarios',
    requiresSidebar: true,
  },
  {
    id: 'admin-courses',
    title: 'Cursos y Matrículas',
    description:
      'Crea grupos académicos, asigna docentes, matricula alumnos y vincula cada curso con su currículo o plan de verano.',
    selector: '[data-tour="nav-courses"]',
    route: '/courses',
    routeLabel: 'Ir a Cursos',
    requiresSidebar: true,
  },
  {
    id: 'admin-curriculum',
    title: 'Currículos y Booklets con IA',
    description:
      'Sube el PDF de un libro o temario para extraer unidades y conceptos automáticamente con IA, edita el borrador y publícalo para tus cursos.',
    selector: '[data-tour="nav-curriculum"]',
    route: '/curriculum',
    routeLabel: 'Ir a Currículos',
    requiresSidebar: true,
  },
  {
    id: 'admin-homework',
    title: 'Deberes IA y Seguimiento Global',
    description:
      'Supervisa los partes semanales de aula, el avance de los alumnos y los resúmenes semanales enviados a las familias.',
    selector: '[data-tour="nav-homework-dashboard"]',
    route: '/homework/dashboard',
    routeLabel: 'Ir a Seguimiento',
    requiresSidebar: true,
  },
  {
    id: 'admin-feedback',
    title: 'Canal privado de Bugs y Sugerencias',
    description:
      'Envía cualquier incidencia o propuesta de mejora directamente al equipo técnico (SuperAdmin) desde este botón.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'admin-help',
    title: 'Tutorial siempre disponible',
    description:
      'Puedes relanzar esta guía interactiva en cualquier momento desde el botón "Tutorial" en la barra superior.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

const SUPERADMIN_STEPS: TutorialStep[] = [
  {
    id: 'sa-welcome',
    title: 'Bienvenido/a al entorno SuperAdmin',
    description:
      'Además de toda la gestión académica y de usuarios, dispones del Panel de Control del sistema y tu bandeja privada de Bugs y Sugerencias.',
  },
  {
    id: 'sa-backoffice',
    title: 'Panel de Control y Bandeja de Bugs/Sugerencias',
    description:
      'Desde aquí supervisas salud de servicios, consumo IA, auditoría, tareas Celery y la pestaña exclusiva "Bugs y Sugerencias" con los reportes privados de docentes y admins.',
    selector: '[data-tour="nav-backoffice"]',
    route: '/backoffice',
    routeLabel: 'Abrir Panel de Control',
    requiresSidebar: true,
  },
  {
    id: 'sa-users',
    title: 'Alta de usuarios con credenciales por email',
    description:
      'Crea cuentas de cualquier rol con contraseña automática y envío de correo de bienvenida o copia rápida en pantalla.',
    selector: '[data-tour="nav-users"]',
    route: '/users',
    routeLabel: 'Ir a Usuarios',
    requiresSidebar: true,
  },
  {
    id: 'sa-feedback-btn',
    title: 'Botón rápido de reporte',
    description:
      'Docentes y administradores ven este mismo botón para enviarte bugs o ideas. Solo tú (SuperAdmin) puedes ver y gestionar esa bandeja.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'sa-help',
    title: 'Relanzar tutorial',
    description:
      'Cada rol tiene su propio recorrido adaptado. Puedes probar o reiniciar el tutorial siempre desde aquí.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

const PARENT_STEPS: TutorialStep[] = [
  {
    id: 'parent-welcome',
    title: '¡Bienvenidos al Área de Familias!',
    description:
      'Aquí podréis seguir el progreso semanal de vuestros hijos en inglés, abrir sus deberes con un clic y hablar directamente con el profesor.',
  },
  {
    id: 'parent-portal',
    title: 'Mis Hijos, Deberes y Comunicaciones',
    description:
      'Consulta los packs pendientes, las rachas de constancia, los resúmenes semanales y responde de forma privada a los avisos del docente.',
    selector: '[data-tour="nav-parent"]',
    route: '/parent',
    routeLabel: 'Ir a Mis Hijos',
    requiresSidebar: true,
  },
  {
    id: 'parent-help',
    title: 'Ayuda siempre a mano',
    description:
      'Si necesitas volver a ver esta guía, pulsa el botón "Tutorial" en la parte superior.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

const STUDENT_STEPS: TutorialStep[] = [
  {
    id: 'student-welcome',
    title: '¡Hola! Bienvenido/a a tus Deberes de Inglés',
    description:
      'Cada día tendrás un pack corto de ejercicios pensados para ti. ¡Completa retos para ganar estrellas y mantener tu racha!',
  },
  {
    id: 'student-homework',
    title: 'Tus packs diarios y Friday Quiz',
    description:
      'Aquí verás tus sesiones de la semana. Si dudas en alguna pregunta, puedes usar las pistas pedagógicas para aprender paso a paso.',
    selector: '[data-tour="nav-student-homework"]',
    route: '/student/homework',
    routeLabel: 'Ir a Mis Deberes',
    requiresSidebar: true,
  },
  {
    id: 'student-help',
    title: '¿Necesitas repasar cómo funciona?',
    description:
      'Pulsa "Tutorial" arriba cuando quieras volver a ver esta guía rápida. ¡Mucho ánimo!',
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

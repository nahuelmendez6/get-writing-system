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
    chapter: '2. AI Homework (Weekly Checklist)',
    title: '"AI Homework" module: weekly or daily starting point',
    description:
      'From here, you log what was covered in class (day by day or for the entire week) so the system automatically generates personalised homework packs for each student according to their pedagogical band.',
    highlights: [
      {
        label: 'Tracking & Families',
        detail:
          'Direct shortcut to the course dashboard to review progress, edit exercises, and send family summaries.',
      },
      {
        label: 'Course Bands',
        detail:
          'Opens the private panel showing each student\'s internal Support, Core, and Plus levels.',
      },
    ],
    selector: '[data-tour="nav-homework"]',
    route: '/homework',
    routeLabel: 'Open AI Homework',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'staff-hw-bands',
    chapter: '2. AI Homework (Weekly Checklist)',
    title: '"Course Bands" button (private internal use)',
    description:
      'Assign each student their pedagogical band (Support, Core, or Plus). The AI automatically adapts the difficulty, hints, and exercise archetypes of each pack to this band.',
    highlights: [
      {
        label: 'Support / Core / Plus',
        detail:
          'Saved instantly with a single click. Adjusts scaffolding without ever labelling or showing the band to the student or family.',
      },
    ],
    tip: 'Review bands at the start of term or whenever you notice a student needs extra support or a greater challenge.',
    selector: '[data-tour="hw-bands-btn"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-selectors',
    chapter: '2. AI Homework (Weekly Checklist)',
    title: 'Course, Curriculum Level, and Active Week Selector',
    description:
      'Choose the group you are working with and the target week. The calendar automatically aligns any date you pick to the Monday of that week.',
    highlights: [
      {
        label: 'Course / Curriculum level',
        detail:
          'Switching courses loads its assigned curriculum profile along with the history of previously covered weeks.',
      },
      {
        label: '← / This week / → / Calendar',
        detail:
          'Navigate across past weeks, the current week, or prepare upcoming weeks in draft.',
      },
    ],
    selector: '[data-tour="hw-selectors"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-scope-bar',
    chapter: '2. AI Homework (Weekly Checklist)',
    title: 'Total flexibility: Full week or Day by day (Mon–Fri)',
    description:
      'Work however suits you best: tick and publish the entire week at once, or tick and publish the topics covered each day as you progress in class.',
    highlights: [
      {
        label: 'Full week',
        detail:
          'Topics ticked here apply to all days (Mon–Fri) and can be published together in a single click.',
      },
      {
        label: 'Monday · Tuesday · Wednesday · Thursday',
        detail:
          'Tick specific topics for each day and publish them independently; unpublished days remain locked for the student until you release them.',
      },
      {
        label: 'Friday ★ (Mini-Quiz)',
        detail:
          'Automatically combines all topics covered during the week to assess genuine mastery.',
      },
    ],
    tip: 'Even if you started by publishing Monday and Wednesday separately, you can click "Publish rest of the week" at any time.',
    selector: '[data-tour="hw-scope-bar"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-filters',
    chapter: '2. AI Homework (Weekly Checklist)',
    title: 'Instant Search, Terms, Holidays, and Summer',
    description:
      'Find any topic in seconds and manage both the regular syllabus and special plans for Christmas, Easter, or Summer.',
    highlights: [
      {
        label: 'Instant search',
        detail:
          'Filters in real time by title, code (e.g. BM1), vocabulary, or grammar (e.g. mustn\'t).',
      },
      {
        label: 'T1 / T2 / T3 / Summer & nested holiday tabs',
        detail:
          'Each term automatically groups its holidays into dedicated nested sub-tabs (e.g. Halloween and Christmas in T1, Carnival and Easter in T2, or any other holiday detected in your files). Under Summer, you can select an annual summary and even enable it for pre-enrolled students.',
      },
      {
        label: 'Book / Bridging / Phonics / Expand–Collapse',
        detail:
          'Each unit includes a "Select unit" button and displays a green "Covered in week X" tag to avoid accidental repetition.',
      },
    ],
    selector: '[data-tour="hw-filters"]',
    route: '/homework',
    autoNavigate: true,
  },
  {
    id: 'staff-hw-summary',
    chapter: '2. AI Homework (Weekly Checklist)',
    title: 'Summary Panel, Notes, Publishing, and Exercise Access',
    description:
      'From the right-hand column, review your selection, give pedagogical guidance to the AI, save drafts, and publish homework.',
    highlights: [
      {
        label: 'Focus or note (weekly or daily)',
        detail:
          'Note common mistakes observed in class; the AI will take this guidance into account when generating exercises.',
      },
      {
        label: 'Save draft / Save changes',
        detail:
          'Saves your selection and notes without publishing yet (or updates an already published log).',
      },
      {
        label: 'Publish [Day] / Publish weekly homework',
        detail:
          'Opens the confirmation summary and triggers automatic generation of personalised packs.',
      },
      {
        label: 'View & edit generated exercises',
        detail:
          'Appears as soon as at least one day is published, letting you jump straight in to review and edit each question.',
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
    chapter: '3. Tracking & Editing',
    title: 'Tracking & Families, Exercises, and Weekly Overview',
    description:
      'This dashboard centralises group oversight: early alerts, daily completion, editing generated exercises, per-student Mirror View, family summaries, and messaging.',
    selector: '[data-tour="nav-homework-dashboard"]',
    route: '/homework/dashboard',
    routeLabel: 'Go to Tracking & Families',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'staff-dash-alerts',
    chapter: '3. Tracking & Editing',
    title: 'Active Pedagogical Alerts',
    description:
      'The system automatically evaluates mid-week and end-of-week performance to warn you about inactive students or concepts where more than 40% of the class is struggling.',
    highlights: [
      {
        label: 'Mark as seen',
        detail:
          'Logs that you have addressed the alert and removes it from the active tray while keeping full traceability.',
      },
    ],
    selector: '[data-tour="dash-alerts"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
  {
    id: 'staff-dash-matrix',
    chapter: '3. Tracking & Editing',
    title: '"Weekly Matrix" tab and per-student actions',
    description:
      'See at a glance which days (Mon–Thu) each student has completed, their Friday Mini-Quiz score, streak, and private band, with 4 direct actions per row:',
    highlights: [
      {
        label: 'Copy weekly link',
        detail:
          'Generates and copies a passwordless magic link (/hw/...) to send to families or primary-age students.',
      },
      {
        label: 'Message',
        detail:
          'Opens the direct messaging thread with that student\'s family.',
      },
      {
        label: 'Reinforcement',
        detail:
          'Creates and sends a personalised mini-pack (1–8 exercises) covering 1 to 5 specific topics with an encouraging note.',
      },
      {
        label: 'Mirror View',
        detail:
          'Opens the side panel with the exact exercises, attempts 1 and 2, hints used, timings (<2s rushing alert), SRS traffic light, and a button to edit that pack.',
      },
    ],
    selector: '[data-tour="dash-tabs"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
  {
    id: 'staff-dash-packs',
    chapter: '3. Tracking & Editing',
    title: '"Generated Exercises" tab: review and edit every question',
    description:
      'Review all AI-generated packs filtered by day (Mon–Fri) and band (Support / Core / Plus). Inspect prompts, options with the correct answer highlighted, hints, and explanations.',
    highlights: [
      {
        label: 'Edit exercises',
        detail:
          'Opens the full visual editor for all 7 exercise types (multiple choice, dialogue, gap-fill, word ordering, A/B boxes, cloze, and phonics). Edit wording, answers, reorder, add or remove questions, or edit raw JSON.',
      },
      {
        label: 'Apply to entire band for this day',
        detail:
          'When saving, propagates your edit in one click to every student in the same band and day who has not started the pack yet (completed packs are automatically protected).',
      },
    ],
    tip: 'You can also launch the editor from an individual student\'s Mirror View if you only want to adjust that specific student\'s pack.',
    selector: '[data-tour="dash-tab-packs"]',
    route: '/homework/dashboard',
    autoNavigate: true,
  },
  {
    id: 'staff-dash-families-comms',
    chapter: '3. Tracking & Editing',
    title: 'Family Summaries & Communications',
    description:
      'Close the loop with families every week using clear, parent-friendly reports (free of jargon or internal bands) and private messaging.',
    highlights: [
      {
        label: 'Family summaries',
        detail:
          'Edit any of the 4 sections, approve the report, send it by email (SMTP), copy WhatsApp-ready text, or open the mobile link (/family-report) and track how many times it was opened.',
      },
      {
        label: 'Communications',
        detail:
          'Two-way chat organised by course and student to answer questions from parents/guardians without sharing personal phone numbers.',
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
    chapter: '4. Curriculum & Booklets',
    title: 'Curriculum & Booklets Catalogue (Admins & Teachers)',
    description:
      'Both leadership and teachers can upload syllabuses, booklets, Bridging modules, and teacher guides to build or update curricula with AI—and edit them manually after publishing.',
    selector: '[data-tour="nav-curriculum"]',
    route: '/curriculum',
    routeLabel: 'Open Curriculum',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'staff-curr-actions',
    chapter: '4. Curriculum & Booklets',
    title: 'Upload Files with AI or Import JSON',
    description:
      'Two fast ways to add a new syllabus or expand an existing one:',
    highlights: [
      {
        label: 'Upload Booklet / Syllabus with AI',
        detail:
          'Upload 1 to 10 files (.pdf, .docx, .txt, .md). The AI extracts units, items, vocabulary, pitfalls, and scaffolding under ZDR privacy (temporary files are deleted upon completion) and opens an editable draft before publishing.',
      },
      {
        label: 'Import JSON',
        detail:
          'Load a JSON file, validating first with "Dry-Run" (change preview) before saving to the database.',
      },
    ],
    selector: '[data-tour="curr-actions"]',
    route: '/curriculum',
    autoNavigate: true,
  },
  {
    id: 'staff-curr-profiles',
    chapter: '4. Curriculum & Booklets',
    title: 'Manually edit a published curriculum',
    description:
      'Each published curriculum profile comes with three direct management buttons:',
    highlights: [
      {
        label: 'Edit manually',
        detail:
          'Opens the visual editor (plus advanced JSON) to modify profile settings and add, reorder, or edit units, items, vocabulary, structures, common errors, and scaffolding. Items with history show an "In use" lock (editable, yet protected against deletion).',
      },
      {
        label: 'Update with files (AI)',
        detail:
          'Upload new documents to enrich the curriculum whilst preserving all existing item codes.',
      },
      {
        label: 'Export JSON',
        detail:
          'Downloads the complete syllabus in structured format for backup or reuse.',
      },
    ],
    selector: '[data-tour="curr-profiles"]',
    route: '/curriculum',
    autoNavigate: true,
  },
  {
    id: 'staff-curr-jobs',
    chapter: '4. Curriculum & Booklets',
    title: 'Recent imports and draft review',
    description:
      'Keeps a full history of AI uploads so you can resume reviewing any draft at any time.',
    highlights: [
      {
        label: 'View progress / Review draft / View details',
        detail:
          'Track processing in real time, refine units or items in the visual draft editor, and click "Publish curriculum to platform" when ready.',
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
    chapter: '1. General Workflow',
    title: 'Welcome to Get Idiomas (Get 10)!',
    description:
      'This interactive guide walks you through every screen and button you will use as a teacher. The end-to-end workflow is straightforward:',
    highlights: [
      {
        label: 'Step 1 · Curriculum & Courses',
        detail:
          'Make sure your course has an assigned curriculum (you can upload files with AI or edit it manually).',
      },
      {
        label: 'Step 2 · AI Homework (Daily or Weekly)',
        detail:
          'Tick the topics covered in class (individual days or full week) and click Publish.',
      },
      {
        label: 'Step 3 · Review / Edit exercises',
        detail:
          'Review the AI-generated questions and tweak them if desired before students complete them.',
      },
      {
        label: 'Step 4 · Tracking & Families',
        detail:
          'Respond to alerts, open Mirror View, send reinforcement packs, and share weekly summaries with families.',
      },
    ],
    tip: 'The tutorial will navigate automatically across screens. Use the ← / → arrows or the "Index" button at the top to jump to any section.',
  },
  ...STAFF_HOMEWORK_FLOW_STEPS,
  ...STAFF_MONITORING_FLOW_STEPS,
  ...STAFF_CURRICULUM_FLOW_STEPS,
  {
    id: 'teacher-courses',
    chapter: '5. My Courses',
    title: 'Courses and group materials space',
    description:
      'View all groups assigned to your account. Clicking a course opens its full profile:',
    highlights: [
      {
        label: 'Upload syllabus / Edit manually / Link profile',
        detail:
          'Upload booklets directly from the course (automatically linked upon publishing), switch the assigned profile, or edit it manually.',
      },
      {
        label: 'Quick links and roster',
        detail:
          'View assigned teachers and enrolled students, and jump in one click to "AI Homework" or "Tracking & Families".',
      },
    ],
    selector: '[data-tour="courses-header"]',
    route: '/courses',
    routeLabel: 'Open Courses',
    autoNavigate: true,
  },
  {
    id: 'teacher-feedback',
    chapter: '6. Support & Help',
    title: '"Report an issue / Suggestion" button',
    description:
      'If you spot a bug or have an idea to improve the digital classroom, click this button in the top bar to send a private notice directly to the technical lead.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'teacher-help',
    chapter: '6. Support & Help',
    title: 'All set! Tutorial always on hand',
    description:
      'Whenever you need to revisit any button or workflow, click "Tutorial" in the top bar and use the "Index" button to jump straight to the chapter you need.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// ADMIN Steps (Full Staff Flow + Users & Courses Administration)
// ---------------------------------------------------------------------------

const ADMIN_STEPS: TutorialStep[] = [
  {
    id: 'admin-welcome',
    chapter: '1. General Workflow',
    title: 'Welcome to the Leadership Dashboard!',
    description:
      'We will walk step by step through every module, button, and workflow available for school leadership and academic coordination:',
    highlights: [
      {
        label: '1 · Users & Courses',
        detail:
          'Create accounts (teachers, students, families), open courses, and manage enrolments.',
      },
      {
        label: '2 · Curriculum & Booklets',
        detail:
          'Upload syllabuses/PDFs with AI, review drafts, and manually edit any published curriculum.',
      },
      {
        label: '3 · AI Homework & Exercises',
        detail:
          'Publish topics day by day or for the full week and review/edit the generated exercises.',
      },
      {
        label: '4 · Tracking & Families',
        detail:
          'Monitor alerts, Mirror View, weekly reports, and family communications.',
      },
    ],
    tip: 'You can use the "Index" button in the top-right corner of the tutorial to jump straight to any section.',
  },
  {
    id: 'admin-users-nav',
    chapter: '2. Users & Credentials',
    title: 'Users Management: onboarding and access policy',
    description:
      'Create, edit, deactivate, or reset credentials for every profile in the academy from a single panel.',
    highlights: [
      {
        label: 'New user',
        detail:
          'Register Students (with automatic quick code like GET3-NAME-01 and family linking), Families, Teachers, or Administrators. Leaving the password blank generates one automatically and sends it by email.',
      },
    ],
    selector: '[data-tour="users-create-btn"]',
    route: '/users',
    routeLabel: 'Go to Users',
    autoNavigate: true,
  },
  {
    id: 'admin-users-filters',
    chapter: '2. Users & Credentials',
    title: 'Credential policy, search, and role filters',
    description:
      'Locate any account instantly and manage row actions (edit details, link children to parents, resend/copy credentials, or activate/deactivate access).',
    highlights: [
      {
        label: 'Search bar & role pills',
        detail:
          'Filter by All, Students, Families, Teachers, or Admins to audit rosters quickly.',
      },
    ],
    selector: '[data-tour="users-filters"]',
    route: '/users',
    autoNavigate: true,
  },
  {
    id: 'admin-courses',
    chapter: '3. Courses & Enrolments',
    title: 'Courses Management: creation, teachers, and students',
    description:
      'Organise the academy\'s academic groups and link each course with its curriculum, teaching staff, and students.',
    highlights: [
      {
        label: 'New course',
        detail:
          'Create a group by choosing an existing curriculum profile or "Upload files from course" to import its booklets straight away.',
      },
      {
        label: 'Inside each course (/courses/:id)',
        detail:
          'Click "Teachers & students" to assign teachers and enrol students (active or pre-enrolled for Summer), or manage the course curriculum directly.',
      },
      {
        label: 'Active / Inactive filter',
        detail:
          'Archive older courses without losing their history of grades, logs, or exercises.',
      },
    ],
    selector: '[data-tour="courses-header"]',
    route: '/courses',
    routeLabel: 'Go to Courses',
    autoNavigate: true,
  },
  ...STAFF_CURRICULUM_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '4. Curriculum & Booklets',
  })),
  ...STAFF_HOMEWORK_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '5. AI Homework (Weekly Checklist)',
  })),
  ...STAFF_MONITORING_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '6. Tracking & Editing',
  })),
  {
    id: 'admin-feedback',
    chapter: '7. Support & Help',
    title: 'Private "Report an issue / Suggestion" channel',
    description:
      'Send any technical issue or improvement idea directly to the SuperAdmin from this button in the top bar.',
    selector: '[data-tour="navbar-feedback"]',
  },
  {
    id: 'admin-help',
    chapter: '7. Support & Help',
    title: 'Tutorial always on hand',
    description:
      'Relaunch this comprehensive guide whenever you need by clicking "Tutorial" above. Use the "Index" button to jump straight to any module.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// SUPERADMIN Steps (Backoffice + Full Administration & Academic Flow)
// ---------------------------------------------------------------------------

const SUPERADMIN_STEPS: TutorialStep[] = [
  {
    id: 'sa-welcome',
    chapter: '1. SuperAdmin Environment',
    title: 'Welcome to the SuperAdmin Environment',
    description:
      'You have complete control over the platform: observability, AI costs, private bug/suggestion inbox, and all academic tools for Leadership and Teachers.',
    tip: 'Use "Index" at the top to jump straight to any technical or academic section.',
  },
  {
    id: 'sa-bo-quick',
    chapter: '1. SuperAdmin Environment',
    title: 'Backoffice: quick links and system health',
    description:
      'The header displays overall infrastructure health (PostgreSQL, Redis, AI Service, Celery) and quick shortcuts to academic management.',
    highlights: [
      {
        label: 'Refresh',
        detail:
          'Refreshes service health, AI usage metrics, Celery tasks, and audit records in real time.',
      },
      {
        label: 'Users · Courses · Curriculum',
        detail:
          'Direct jumps to administration modules without going through the side menu.',
      },
    ],
    selector: '[data-tour="bo-quick-actions"]',
    route: '/backoffice',
    routeLabel: 'Open Backoffice',
    autoNavigate: true,
  },
  {
    id: 'sa-bo-tabs',
    chapter: '1. SuperAdmin Environment',
    title: 'The 5 operational tabs in Backoffice',
    description:
      'Each tab covers a core technical and operational pillar of the platform:',
    highlights: [
      {
        label: 'Dashboard & Health',
        detail:
          'Active user/course KPIs, service latencies, and status of the database, Redis, and AI Service.',
      },
      {
        label: 'Bugs & Suggestions',
        detail:
          'SuperAdmin-only inbox where you receive and manage reports submitted by teachers and admins.',
      },
      {
        label: 'AI Usage & Costs',
        detail:
          'Token and cost tracking in USD and EUR, spending alerts, and a form to configure daily or monthly budgets.',
      },
      {
        label: 'Logs & Audit · Celery Tasks & Ops',
        detail:
          'Audit event search by level/category, async task queue, and direct links to Dozzle and Flower.',
      },
    ],
    selector: '[data-tour="bo-tabs"]',
    route: '/backoffice',
    autoNavigate: true,
  },
  {
    id: 'sa-users',
    chapter: '2. Users & Courses',
    title: 'Users Management (including SuperAdmin and Admins)',
    description:
      'Create accounts for any role, manage automated email passwords, link families with students, and enable or disable access.',
    selector: '[data-tour="users-create-btn"]',
    route: '/users',
    routeLabel: 'Go to Users',
    autoNavigate: true,
  },
  {
    id: 'sa-courses',
    chapter: '2. Users & Courses',
    title: 'Courses, Enrolments, and Course Curricula',
    description:
      'Create courses, assign teachers and students, and manage curriculum uploads or manual edits directly from the course profile.',
    selector: '[data-tour="courses-header"]',
    route: '/courses',
    routeLabel: 'Go to Courses',
    autoNavigate: true,
  },
  ...STAFF_CURRICULUM_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '3. Curriculum & Booklets',
  })),
  ...STAFF_HOMEWORK_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '4. AI Homework (Weekly Checklist)',
  })),
  ...STAFF_MONITORING_FLOW_STEPS.map((s) => ({
    ...s,
    chapter: '5. Tracking & Editing',
  })),
  {
    id: 'sa-feedback-btn',
    chapter: '6. Support & Help',
    title: 'Quick report button and Tutorial',
    description:
      'Teachers and admins use "Report an issue / Suggestion" to send you reports. From "Tutorial", you can relaunch this full guide at any time.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// PARENT Steps (Exhaustive Family Flow)
// ---------------------------------------------------------------------------

const PARENT_STEPS: TutorialStep[] = [
  {
    id: 'parent-welcome',
    chapter: '1. Welcome',
    title: 'Welcome to the Get Idiomas Family Area!',
    description:
      'From this portal, you can support your children\'s daily English practice in just a few minutes—no complicated passwords and direct communication with their teacher.',
    highlights: [
      {
        label: '1-click practice',
        detail:
          'Open today\'s homework session directly so your child can practise on mobile, tablet, or computer.',
      },
      {
        label: 'Weekly family summaries',
        detail:
          'Every week you will receive a clear summary of what was covered, how consistent they were, and a 2-minute tip to try at home.',
      },
    ],
  },
  {
    id: 'parent-tabs',
    chapter: '2. Family Portal',
    title: 'The two main sections of your portal',
    description:
      'Switch effortlessly between your children\'s progress and messages with their teacher:',
    highlights: [
      {
        label: 'Children, Homework & Summaries',
        detail:
          'If you have more than one linked child, you can switch between them, see their streak and stars, click "Open today\'s homework", and read their weekly summaries.',
      },
      {
        label: 'Messages with the teacher',
        detail:
          'Private two-way inbox to receive updates from the teacher and reply directly.',
      },
    ],
    selector: '[data-tour="parent-tabs"]',
    route: '/parent',
    routeLabel: 'Go to Family Area',
    autoNavigate: true,
  },
  {
    id: 'parent-portal-nav',
    chapter: '2. Family Portal',
    title: 'Quick access from the side menu',
    description:
      'Whenever you open your child\'s homework, you can return to the family portal from "My Children & Homework" in the side menu.',
    selector: '[data-tour="nav-parent"]',
    route: '/parent',
    requiresSidebar: true,
  },
  {
    id: 'parent-help',
    chapter: '3. Help',
    title: 'Guide always available',
    description:
      'If you ever want a refresher on how any option in the family portal works, click the "Tutorial" button in the top bar.',
    selector: '[data-tour="navbar-tutorial"]',
  },
];

// ---------------------------------------------------------------------------
// STUDENT Steps (Friendly, Clear Student Flow)
// ---------------------------------------------------------------------------

const STUDENT_STEPS: TutorialStep[] = [
  {
    id: 'student-welcome',
    chapter: '1. Let\'s Practise!',
    title: 'Hi! Welcome to your English Homework',
    description:
      'Every week your teacher will set short 10-minute missions to practise the exact topics you covered in class. The more you practise, the more stars and badges you earn!',
    highlights: [
      {
        label: 'Daily missions (Monday to Thursday)',
        detail:
          'Varied interactive challenges: multiple choice, gap-fill, word ordering, dialogues, and sorting.',
      },
      {
        label: 'Friday Mini-Quiz ★',
        detail:
          'A fun end-of-week review to show everything you have mastered.',
      },
    ],
  },
  {
    id: 'student-homework-flow',
    chapter: '2. How the exercises work',
    title: 'Weekly bar, 2 attempts, and helpful hints',
    description:
      'In "My Homework" you will see the days of the week (M, T, W, Th, F★), your stars, your streak, and any pending activities.',
    highlights: [
      {
        label: 'Days of the week (Mon–Fri)',
        detail:
          'Green days are already completed; earlier unfinished days show "Start" so you can catch up; days your teacher has not published yet appear locked until they open.',
      },
      {
        label: '2 attempts + Smart hint',
        detail:
          'If you miss on the first try, no worries! A hint will appear to help you get it right on your second attempt. If it is still tricky, you will see an explanation so you can learn it.',
      },
      {
        label: 'Reinforcement & Specials',
        detail:
          'If your teacher sends you an extra reinforcement pack or activates Christmas, Easter, or Summer activities, they will appear right on your main screen.',
      },
    ],
    selector: '[data-tour="nav-student-homework"]',
    route: '/student/homework',
    routeLabel: 'Go to My Homework',
    autoNavigate: true,
    requiresSidebar: true,
  },
  {
    id: 'student-help',
    chapter: '3. Help',
    title: 'Questions? Replay this guide anytime',
    description:
      'Click the "Tutorial" button at the top whenever you want a reminder of how missions work. Keep up the great work!',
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

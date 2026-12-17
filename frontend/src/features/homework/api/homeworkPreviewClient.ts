import type {
  CourseEnrollmentTeacher,
  CourseRosterResponse,
  CurriculumProfileSummary,
  CurriculumProfileTree,
  CurriculumUnitTree,
  HomeworkCourseOption,
  ItemCoveredWeek,
  LearningBandUpdatePayload,
  WeeklyClassLog,
  WeeklyClassLogCreatePayload,
  WeeklyClassLogPublishResponse,
  WeeklyClassLogUpdatePayload,
} from '../types/homework';
import {
  getStoredAccessToken,
  HomeworkApiClient,
  HomeworkApiError,
  HttpHomeworkApiClient,
  resolveApiBaseUrl,
} from './homeworkApi';
import { getCurrentMondayIsoDate, shiftMondayIsoDate } from '../utils/weekUtils';

const NOW_ISO = '2026-09-01T08:00:00Z';
const PROFILE_GET3_ID = '11111111-1111-4111-8111-111111111103';
const COURSE_GET3_MON_ID = '22222222-2222-4222-8222-222222222201';
const COURSE_GET3_WED_ID = '22222222-2222-4222-8222-222222222202';

const PREVIEW_COURSES: HomeworkCourseOption[] = [
  {
    id: COURSE_GET3_MON_ID,
    code: 'GET3-MON-1740',
    name: 'GET 3 Monday 17:40 (Piloto)',
    level: 'GET_3',
    curriculum_profile_id: PROFILE_GET3_ID,
  },
  {
    id: COURSE_GET3_WED_ID,
    code: 'GET3-WED-1740',
    name: 'GET 3 Wednesday 17:40',
    level: 'GET_3',
    curriculum_profile_id: PROFILE_GET3_ID,
  },
];

const PREVIEW_PROFILE_SUMMARY: CurriculumProfileSummary = {
  id: PROFILE_GET3_ID,
  code: 'GET_3',
  name: 'GET 3 — Team Up Now 3 + Movers Bridging',
  age_min: 8,
  age_max: 10,
  cefr_level: 'A1+',
  session_minutes_target: 10,
  exercises_per_daily_pack: 7,
  exercises_per_friday_quiz: 10,
  allowed_archetypes: [
    'multiple_choice',
    'dialogue_response',
    'fill_blank_bank',
    'word_unscramble',
    'bucket_sort',
    'short_text_cloze',
  ],
  band_defaults: { support: {}, core: {}, plus: {} },
  tone_guidelines: 'British English, warm, clear, encouraging.',
  created_at: NOW_ISO,
  updated_at: NOW_ISO,
};

function buildPreviewUnits(): CurriculumUnitTree[] {
  const mkItem = (
    id: string,
    unitId: string,
    code: string,
    title: string,
    itemType: CurriculumUnitTree['items'][number]['item_type'],
    sortOrder: number,
    targetWords: string[],
    traps: string[] = [],
  ): CurriculumUnitTree['items'][number] => ({
    id,
    unit_id: unitId,
    code,
    title,
    item_type: itemType,
    target_content: { topics: targetWords },
    common_traps: traps,
    scaffolding_rules: {},
    few_shot_examples: [],
    recycles_item_codes: [],
    sort_order: sortOrder,
    version: 1,
    created_at: NOW_ISO,
    updated_at: NOW_ISO,
    covered_weeks: [],
  });

  return [
    {
      id: '33333333-3333-4333-8333-333333330001',
      profile_id: PROFILE_GET3_ID,
      code: 'GET3-U1',
      title: 'Unit 1: Free Time & Daily Routines',
      unit_type: 'book',
      term: 1,
      sort_order: 1,
      paired_unit_code: null,
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
      items: [
        mkItem(
          '44444444-4444-4444-8444-444444440101',
          '33333333-3333-4333-8333-333333330001',
          'GET3-U1-VOC-01',
          'Free-time activities & hobbies',
          'vocabulary',
          1,
          ['play chess', 'go swimming', 'do karate', 'read comics'],
          ['play vs do vs go collocations'],
        ),
        mkItem(
          '44444444-4444-4444-8444-444444440102',
          '33333333-3333-4333-8333-333333330001',
          'GET3-U1-GRM-01',
          'Present Simple + adverbs of frequency',
          'grammar',
          2,
          ['always', 'usually', 'sometimes', 'never'],
          ['3rd person -s omission'],
        ),
      ],
    },
    {
      id: '33333333-3333-4333-8333-333333330002',
      profile_id: PROFILE_GET3_ID,
      code: 'GET3-U2',
      title: 'Unit 2: Shopping & Money',
      unit_type: 'book',
      term: 1,
      sort_order: 3,
      paired_unit_code: 'GET3-BM1',
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
      items: [
        mkItem(
          '44444444-4444-4444-8444-444444440201',
          '33333333-3333-4333-8333-333333330002',
          'GET3-U2-VOC-01',
          'Shops, prices & numbers 100–1,000',
          'vocabulary',
          1,
          ['bookshop', 'chemist', 'pound', 'pence'],
        ),
        mkItem(
          '44444444-4444-4444-8444-444444440202',
          '33333333-3333-4333-8333-333333330002',
          'GET3-U2-GRM-01',
          'How much is/are...? & buying dialogues',
          'grammar',
          2,
          ['How much is it?', 'How much are they?'],
          ['is vs are with plural items'],
        ),
      ],
    },
    {
      id: '33333333-3333-4333-8333-333333330003',
      profile_id: PROFILE_GET3_ID,
      code: 'GET3-BM1',
      title: 'Bridging Module 1: Shop Talk',
      unit_type: 'bridging',
      term: 1,
      sort_order: 4,
      paired_unit_code: 'GET3-U2',
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
      items: [
        mkItem(
          '44444444-4444-4444-8444-444444440301',
          '33333333-3333-4333-8333-333333330003',
          'GET3-BM1-BRG-01',
          'Polite requests & offers (Can I have / Shall I / Would you like)',
          'bridging',
          1,
          ['Can I have...?', 'Would you like...?', 'Shall I help?'],
          ['Would you like vs Do you like'],
        ),
      ],
    },
    {
      id: '33333333-3333-4333-8333-333333330004',
      profile_id: PROFILE_GET3_ID,
      code: 'GET3-U4',
      title: 'Unit 4: Jobs, Duties & Health',
      unit_type: 'book',
      term: 1,
      sort_order: 5,
      paired_unit_code: 'GET3-BM2',
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
      items: [
        mkItem(
          '44444444-4444-4444-8444-444444440401',
          '33333333-3333-4333-8333-333333330004',
          'GET3-U4-VOC-01',
          'Jobs & at the doctor vocabulary',
          'vocabulary',
          1,
          ['nurse', 'mechanic', 'headache', 'temperature'],
        ),
        mkItem(
          '44444444-4444-4444-8444-444444440402',
          '33333333-3333-4333-8333-333333330004',
          'GET3-U4-GRM-01',
          "Obligation & prohibition (have to, mustn't vs don't have to)",
          'grammar',
          2,
          ['have to', 'has to', "mustn't", "don't have to"],
          ["Never confuse mustn't (not allowed) with don't have to (not necessary)"],
        ),
      ],
    },
    {
      id: '33333333-3333-4333-8333-333333330005',
      profile_id: PROFILE_GET3_ID,
      code: 'GET3-BM2',
      title: 'Bridging Module 2: Jobs and Duties',
      unit_type: 'bridging',
      term: 1,
      sort_order: 6,
      paired_unit_code: 'GET3-U4',
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
      items: [
        mkItem(
          '44444444-4444-4444-8444-444444440501',
          '33333333-3333-4333-8333-333333330005',
          'GET3-BM2-BRG-01',
          'Why / Because functional dialogues (Movers Part 2)',
          'bridging',
          1,
          ['Why...?', 'Because...'],
        ),
      ],
    },
    {
      id: '33333333-3333-4333-8333-333333330006',
      profile_id: PROFILE_GET3_ID,
      code: 'GET3-BM4',
      title: 'Bridging Module 4: Story Time',
      unit_type: 'bridging',
      term: 3,
      sort_order: 12,
      paired_unit_code: null,
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
      items: [
        mkItem(
          '44444444-4444-4444-8444-444444440601',
          '33333333-3333-4333-8333-333333330006',
          'GET3-BM4-RW-01',
          'Past Simple connectors & Movers Part 5 (1–3 words)',
          'reading_writing',
          1,
          ['first', 'then', 'after that', 'finally'],
          ['1-3 word limit in Movers Part 5'],
        ),
      ],
    },
  ];
}

/**
 * DEV-ONLY in-memory preview adapter with synthetic zero-PII roster data.
 * Strictly disabled in production builds (import.meta.env.PROD).
 */
export class DevPreviewHomeworkApiClient implements HomeworkApiClient {
  public readonly mode = 'dev_preview' as const;
  private readonly units: CurriculumUnitTree[] = buildPreviewUnits();
  private readonly logs: Map<string, WeeklyClassLog> = new Map();
  private readonly rosters: Map<string, CourseRosterResponse> = new Map();

  constructor() {
    const previousMonday = shiftMondayIsoDate(getCurrentMondayIsoDate(), -1);
    const seedLogId = '55555555-5555-4555-8555-555555550001';
    this.logs.set(seedLogId, {
      id: seedLogId,
      course_id: COURSE_GET3_MON_ID,
      teacher_id: 'teacher-preview',
      week_start_date: previousMonday,
      curriculum_item_ids: [
        '44444444-4444-4444-8444-444444440101',
        '44444444-4444-4444-8444-444444440102',
      ],
      teacher_notes: 'Reforzar la -s de tercera persona en Present Simple.',
      status: 'published',
      published_at: NOW_ISO,
      created_at: NOW_ISO,
      updated_at: NOW_ISO,
    });

    this.rosters.set(COURSE_GET3_MON_ID, {
      course_id: COURSE_GET3_MON_ID,
      course_code: 'GET3-MON-1740',
      course_name: 'GET 3 Monday 17:40 (Piloto)',
      curriculum_profile_id: PROFILE_GET3_ID,
      students: [
        {
          enrollment_id: '66666666-6666-4666-8666-666666660001',
          course_id: COURSE_GET3_MON_ID,
          student_id: '77777777-7777-4777-8777-777777770001',
          first_name: 'Alumno',
          full_name: 'Alumno Demo 1',
          status: 'active',
          learning_band: 'support',
          updated_at: NOW_ISO,
        },
        {
          enrollment_id: '66666666-6666-4666-8666-666666660002',
          course_id: COURSE_GET3_MON_ID,
          student_id: '77777777-7777-4777-8777-777777770002',
          first_name: 'Alumna',
          full_name: 'Alumna Demo 2',
          status: 'active',
          learning_band: 'core',
          updated_at: NOW_ISO,
        },
        {
          enrollment_id: '66666666-6666-4666-8666-666666660003',
          course_id: COURSE_GET3_MON_ID,
          student_id: '77777777-7777-4777-8777-777777770003',
          first_name: 'Alumno',
          full_name: 'Alumno Demo 3',
          status: 'active',
          learning_band: 'plus',
          updated_at: NOW_ISO,
        },
      ],
    });

    this.rosters.set(COURSE_GET3_WED_ID, {
      course_id: COURSE_GET3_WED_ID,
      course_code: 'GET3-WED-1740',
      course_name: 'GET 3 Wednesday 17:40',
      curriculum_profile_id: PROFILE_GET3_ID,
      students: [
        {
          enrollment_id: '66666666-6666-4666-8666-666666660004',
          course_id: COURSE_GET3_WED_ID,
          student_id: '77777777-7777-4777-8777-777777770004',
          first_name: 'Alumna',
          full_name: 'Alumna Demo 4',
          status: 'active',
          learning_band: 'core',
          updated_at: NOW_ISO,
        },
      ],
    });
  }

  public async listTeacherCourses(): Promise<HomeworkCourseOption[]> {
    return [...PREVIEW_COURSES];
  }

  public async listProfiles(): Promise<CurriculumProfileSummary[]> {
    return [PREVIEW_PROFILE_SUMMARY];
  }

  public async getProfileTree(
    profileId: string,
    courseId?: string,
  ): Promise<CurriculumProfileTree> {
    if (profileId !== PROFILE_GET3_ID) {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        `Perfil curricular '${profileId}' no encontrado.`,
      );
    }

    const coverageMap = new Map<string, ItemCoveredWeek[]>();
    if (courseId) {
      const courseLogs = Array.from(this.logs.values())
        .filter((log) => log.course_id === courseId)
        .sort((a, b) => a.week_start_date.localeCompare(b.week_start_date));
      for (const log of courseLogs) {
        for (const itemId of log.curriculum_item_ids) {
          const existing = coverageMap.get(itemId) ?? [];
          existing.push({
            weekly_log_id: log.id,
            week_start_date: log.week_start_date,
            status: log.status,
          });
          coverageMap.set(itemId, existing);
        }
      }
    }

    return {
      ...PREVIEW_PROFILE_SUMMARY,
      units: this.units.map((unit) => ({
        ...unit,
        items: unit.items.map((item) => ({
          ...item,
          covered_weeks: coverageMap.get(item.id) ?? [],
        })),
      })),
    };
  }

  public async getCourseRoster(courseId: string): Promise<CourseRosterResponse> {
    const roster = this.rosters.get(courseId);
    if (!roster) {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        `Curso '${courseId}' no encontrado.`,
      );
    }
    return {
      ...roster,
      students: roster.students.map((s) => ({ ...s })),
    };
  }

  public async updateStudentBand(
    courseId: string,
    studentId: string,
    payload: LearningBandUpdatePayload,
  ): Promise<CourseEnrollmentTeacher> {
    const roster = this.rosters.get(courseId);
    if (!roster) {
      throw new HomeworkApiError(404, 'RESOURCE_NOT_FOUND', 'Curso no encontrado.');
    }
    const target = roster.students.find((s) => s.student_id === studentId);
    if (!target) {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        'Matrícula no encontrada para este alumno en el curso.',
      );
    }
    const now = new Date().toISOString();
    target.learning_band = payload.learning_band;
    target.updated_at = now;
    return {
      id: target.enrollment_id,
      course_id: target.course_id,
      student_id: target.student_id,
      status: target.status,
      learning_band: target.learning_band,
      created_at: NOW_ISO,
      updated_at: now,
    };
  }

  public async createWeeklyLog(
    payload: WeeklyClassLogCreatePayload,
  ): Promise<WeeklyClassLog> {
    const duplicate = Array.from(this.logs.values()).find(
      (l) =>
        l.course_id === payload.course_id &&
        l.week_start_date === payload.week_start_date,
    );
    if (duplicate) {
      throw new HomeworkApiError(
        409,
        'WEEKLY_LOG_ALREADY_EXISTS',
        'Ya existe un parte semanal para este curso en la semana indicada.',
      );
    }
    const now = new Date().toISOString();
    const log: WeeklyClassLog = {
      id: `preview-log-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
      course_id: payload.course_id,
      teacher_id: 'teacher-preview',
      week_start_date: payload.week_start_date,
      curriculum_item_ids: Array.from(new Set(payload.curriculum_item_ids)),
      teacher_notes: payload.teacher_notes,
      status: 'draft',
      published_at: null,
      created_at: now,
      updated_at: now,
    };
    this.logs.set(log.id, log);
    return { ...log, curriculum_item_ids: [...log.curriculum_item_ids] };
  }

  public async listWeeklyLogs(courseId: string): Promise<WeeklyClassLog[]> {
    return Array.from(this.logs.values())
      .filter((l) => l.course_id === courseId)
      .sort((a, b) => b.week_start_date.localeCompare(a.week_start_date))
      .map((l) => ({ ...l, curriculum_item_ids: [...l.curriculum_item_ids] }));
  }

  public async getWeeklyLog(logId: string): Promise<WeeklyClassLog> {
    const log = this.logs.get(logId);
    if (!log) {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        'Parte semanal no encontrado.',
      );
    }
    return { ...log, curriculum_item_ids: [...log.curriculum_item_ids] };
  }

  public async updateWeeklyLog(
    logId: string,
    payload: WeeklyClassLogUpdatePayload,
  ): Promise<WeeklyClassLog> {
    const log = this.logs.get(logId);
    if (!log) {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        'Parte semanal no encontrado.',
      );
    }
    if (payload.curriculum_item_ids !== undefined) {
      const unique = Array.from(new Set(payload.curriculum_item_ids));
      if (log.status === 'published' && unique.length === 0) {
        throw new HomeworkApiError(
          409,
          'PUBLISHED_LOG_REQUIRES_ITEMS',
          'Un parte semanal publicado debe conservar al menos un ítem curricular.',
        );
      }
      log.curriculum_item_ids = unique;
    }
    if ('teacher_notes' in payload) {
      log.teacher_notes = payload.teacher_notes ?? null;
    }
    log.updated_at = new Date().toISOString();
    return { ...log, curriculum_item_ids: [...log.curriculum_item_ids] };
  }

  public async publishWeeklyLog(
    logId: string,
    payload?: { day_indices?: number[] | null },
  ): Promise<WeeklyClassLogPublishResponse> {
    const log = this.logs.get(logId);
    if (!log) {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        'Parte semanal no encontrado.',
      );
    }
    const requestedDays =
      payload?.day_indices && payload.day_indices.length > 0
        ? Array.from(new Set(payload.day_indices)).sort((a, b) => a - b)
        : [1, 2, 3, 4, 5];
    const alreadyPublished = new Set(
      log.status === 'published'
        ? log.published_days && log.published_days.length > 0
          ? log.published_days
          : [1, 2, 3, 4, 5]
        : [],
    );
    const newlyPublished = requestedDays.filter((d) => !alreadyPublished.has(d));
    if (newlyPublished.length === 0) {
      throw new HomeworkApiError(
        409,
        'WEEKLY_LOG_ALREADY_PUBLISHED',
        'El parte semanal ya se encuentra publicado.',
      );
    }
    if (log.curriculum_item_ids.length < 1) {
      throw new HomeworkApiError(
        409,
        'WEEKLY_LOG_EMPTY_ITEMS',
        'Debe seleccionar al menos un ítem curricular antes de publicar el parte semanal.',
      );
    }
    const now = new Date().toISOString();
    const mergedDays = Array.from(
      new Set([...alreadyPublished, ...newlyPublished]),
    ).sort((a, b) => a - b);
    log.status = 'published';
    log.published_days = mergedDays;
    log.is_full_week_published = mergedDays.length === 5;
    log.published_at = log.published_at ?? now;
    log.updated_at = now;
    return {
      ...log,
      curriculum_item_ids: [...log.curriculum_item_ids],
      newly_published_days: newlyPublished,
      generation_hook_dispatched: false,
    };
  }
}

let devPreviewSingleton: DevPreviewHomeworkApiClient | null = null;

/**
 * Resolve the active HomeworkApiClient:
 * - In production (import.meta.env.PROD): ALWAYS uses the real HttpHomeworkApiClient.
 * - In local development without a stored JWT token: uses DevPreviewHomeworkApiClient
 *   so the UI works end-to-end before FE-01 backend login is active.
 */
export function createDefaultHomeworkApiClient(): HomeworkApiClient {
  const env = (import.meta as ImportMeta & {
    env?: { DEV?: boolean; PROD?: boolean };
  }).env;
  const isDev = Boolean(env?.DEV);
  const hasJwtToken = Boolean(getStoredAccessToken());

  if (isDev && !hasJwtToken) {
    if (!devPreviewSingleton) {
      devPreviewSingleton = new DevPreviewHomeworkApiClient();
    }
    return devPreviewSingleton;
  }

  return new HttpHomeworkApiClient({
    baseUrl: resolveApiBaseUrl(),
    getToken: getStoredAccessToken,
  });
}

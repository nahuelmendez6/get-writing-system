import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

import { CurriculumDraftEditor } from '../src/features/curriculum/components/CurriculumDraftEditor';
import { CurriculumUploadModal } from '../src/features/curriculum/components/CurriculumUploadModal';
import { IngestionProgressBanner } from '../src/features/curriculum/components/IngestionProgressBanner';
import { PublishedCurriculumEditor } from '../src/features/curriculum/components/PublishedCurriculumEditor';
import { CurriculumManagementPage } from '../src/features/curriculum/pages/CurriculumManagementPage';
import type {
  CurriculumIngestionJobDetail,
  CurriculumProfileEditorResponse,
} from '../src/features/curriculum/types/curriculumIngest';
import {
  HomeworkApiError,
  HttpHomeworkApiClient,
  parseHomeworkApiError,
} from '../src/features/homework/api/homeworkApi';
import { DevPreviewHomeworkApiClient } from '../src/features/homework/api/homeworkPreviewClient';
import {
  DevPreviewStudentHomeworkApiClient,
  HttpStudentHomeworkApiClient,
} from '../src/features/homework/api/studentHomeworkApi';
import {
  DevPreviewHomeworkMonitoringApiClient,
  HttpHomeworkMonitoringApiClient,
} from '../src/features/homework/api/monitoringApi';
import {
  CourseBandsDrawer,
  PRIVATE_BAND_DISCLAIMER,
} from '../src/features/homework/components/CourseBandsDrawer';
import { CurriculumUnitAccordion } from '../src/features/homework/components/CurriculumUnitAccordion';
import { PublishWeeklyLogModal } from '../src/features/homework/components/PublishWeeklyLogModal';
import { FamilySummariesTab } from '../src/features/homework/components/monitoring/FamilySummariesTab';
import {
  ExerciseTeacherPreview,
  HomeworkPackEditorModal,
} from '../src/features/homework/components/monitoring/HomeworkPackEditorModal';
import { StudentMirrorDrawer } from '../src/features/homework/components/monitoring/StudentMirrorDrawer';
import { BucketSortCard } from '../src/features/homework/components/player/BucketSortCard';
import { DialogueResponseCard } from '../src/features/homework/components/player/DialogueResponseCard';
import { FillBlankBankCard } from '../src/features/homework/components/player/FillBlankBankCard';
import { MultipleChoiceCard } from '../src/features/homework/components/player/MultipleChoiceCard';
import { PhonicsSoundMatchCard } from '../src/features/homework/components/player/PhonicsSoundMatchCard';
import { ShortTextClozeCard } from '../src/features/homework/components/player/ShortTextClozeCard';
import { WordUnscrambleCard } from '../src/features/homework/components/player/WordUnscrambleCard';
import { FamilyReportPage } from '../src/features/homework/pages/FamilyReportPage';
import { HomeworkCourseDashboardPage } from '../src/features/homework/pages/HomeworkCourseDashboardPage';
import {
  DAILY_MISSION_COMPLETE_MESSAGE,
  HomeworkPlayerPage,
} from '../src/features/homework/pages/HomeworkPlayerPage';
import { WeeklyLogChecklistPage } from '../src/features/homework/pages/WeeklyLogChecklistPage';
import {
  resolvePlayerTheme,
  type StudentHomeworkSessionResponse,
} from '../src/features/homework/types/studentSession';
import { AuthProvider } from '../src/contexts/AuthContext';
import { DataProvider } from '../src/contexts/DataContext';
import { ToastProvider } from '../src/contexts/ToastContext';
import { InteractiveTutorial } from '../src/features/tutorial/InteractiveTutorial';
import { getTutorialStepsForRole } from '../src/features/tutorial/tutorialSteps';
import type {
  CourseRosterStudent,
  CurriculumUnitTree,
} from '../src/features/homework/types/homework';
import {
  ALL_HOMEWORK_ARCHETYPES,
  isHomeworkArchetype,
  type ExerciseUnion,
  type HomeworkPackOutput,
} from '../src/features/homework/types/exercises';
import {
  getTermNestedFestivities,
  resolveUnitSeasonTag,
} from '../src/features/homework/utils/seasonalUtils';
import {
  applyOptimisticBand,
  countBandDistribution,
  countItemsByUnitType,
  filterCurriculumTree,
  formatPreviouslyCoveredLabel,
  getPriorCoveredWeeks,
  revertOptimisticBand,
} from '../src/features/homework/utils/treeUtils';
import {
  formatShortWeekBadge,
  formatWeekRangeLabel,
  getIsoWeekNumber,
  shiftMondayIsoDate,
  toMondayIsoDate,
} from '../src/features/homework/utils/weekUtils';

// ---------------------------------------------------------------------------
// 1. Week Utilities
// ---------------------------------------------------------------------------

test('toMondayIsoDate snaps any weekday (Mon..Sun) to the Monday of that ISO week', () => {
  assert.equal(toMondayIsoDate('2026-09-14'), '2026-09-14'); // Monday
  assert.equal(toMondayIsoDate('2026-09-16'), '2026-09-14'); // Wednesday
  assert.equal(toMondayIsoDate('2026-09-19'), '2026-09-14'); // Saturday
  assert.equal(toMondayIsoDate('2026-09-20'), '2026-09-14'); // Sunday
  assert.equal(toMondayIsoDate('2026-09-21'), '2026-09-21'); // Next Monday
});

test('shiftMondayIsoDate shifts weeks across month and year boundaries', () => {
  assert.equal(shiftMondayIsoDate('2026-09-28', 1), '2026-10-05');
  assert.equal(shiftMondayIsoDate('2026-01-05', -1), '2025-12-29');
  assert.equal(getIsoWeekNumber('2026-09-14'), 38);
  assert.match(formatWeekRangeLabel('2026-09-14'), /14–18 sep 2026 \(Sem\. 38\)/);
  assert.equal(formatShortWeekBadge('2026-09-14'), 'semana 38 (14 sep)');
});

// ---------------------------------------------------------------------------
// 2. Tree Filtering, Coverage Labels & Optimistic Band Helpers
// ---------------------------------------------------------------------------

const SAMPLE_UNITS: CurriculumUnitTree[] = [
  {
    id: 'u-1',
    profile_id: 'p-1',
    code: 'GET3-U4',
    title: 'Jobs & Duties',
    unit_type: 'book',
    term: 1,
    sort_order: 1,
    paired_unit_code: 'GET3-BM2',
    created_at: '2026-09-01T00:00:00Z',
    updated_at: '2026-09-01T00:00:00Z',
    items: [
      {
        id: 'i-1',
        unit_id: 'u-1',
        code: 'GET3-U4-GRM-01',
        title: "Obligation (have to, mustn't vs don't have to)",
        item_type: 'grammar',
        target_content: { structures: ["mustn't", "don't have to"] },
        common_traps: [],
        scaffolding_rules: {},
        few_shot_examples: [],
        recycles_item_codes: [],
        sort_order: 1,
        version: 1,
        created_at: '2026-09-01T00:00:00Z',
        updated_at: '2026-09-01T00:00:00Z',
        covered_weeks: [
          {
            weekly_log_id: 'log-prev',
            week_start_date: '2026-09-14',
            status: 'published',
          },
          {
            weekly_log_id: 'log-curr',
            week_start_date: '2026-09-21',
            status: 'draft',
          },
        ],
      },
    ],
  },
  {
    id: 'u-2',
    profile_id: 'p-1',
    code: 'GET3-BM2',
    title: 'Bridging Module 2: Jobs and Duties',
    unit_type: 'bridging',
    term: 2,
    sort_order: 2,
    paired_unit_code: 'GET3-U4',
    created_at: '2026-09-01T00:00:00Z',
    updated_at: '2026-09-01T00:00:00Z',
    items: [
      {
        id: 'i-2',
        unit_id: 'u-2',
        code: 'GET3-BM2-BRG-01',
        title: 'Why / Because dialogues',
        item_type: 'bridging',
        target_content: { words: ['doctor', 'headache'] },
        common_traps: [],
        scaffolding_rules: {},
        few_shot_examples: [],
        recycles_item_codes: [],
        sort_order: 1,
        version: 1,
        created_at: '2026-09-01T00:00:00Z',
        updated_at: '2026-09-01T00:00:00Z',
        covered_weeks: [],
      },
    ],
  },
];

test('filterCurriculumTree filters by unitType, term, seasonSubFilter, and instant search query', () => {
  const counts = countItemsByUnitType(SAMPLE_UNITS);
  assert.deepEqual(counts, {
    all: 2,
    book: 1,
    bridging: 1,
    phonics: 0,
    festivity: 0,
    summer_review: 0,
  });

  const bridgingOnly = filterCurriculumTree(SAMPLE_UNITS, {
    unitType: 'bridging',
    term: 'all',
    searchQuery: '',
  });
  assert.equal(bridgingOnly.length, 1);
  assert.equal(bridgingOnly[0].code, 'GET3-BM2');

  const searchHit = filterCurriculumTree(SAMPLE_UNITS, {
    unitType: 'all',
    term: 'all',
    searchQuery: 'headache',
  });
  assert.equal(searchHit.length, 1);
  assert.equal(searchHit[0].items[0].code, 'GET3-BM2-BRG-01');

  const priorWeeks = getPriorCoveredWeeks(SAMPLE_UNITS[0].items[0], '2026-09-21');
  assert.equal(priorWeeks.length, 1);
  assert.equal(
    formatPreviouslyCoveredLabel(priorWeeks),
    'Ya visto en semana 38 (14 sep)',
  );

  // Seasonal sub-tabs (Christmas in T1, Easter in T2) & Summer Review (term 4)
  const seasonalUnits: CurriculumUnitTree[] = [
    ...SAMPLE_UNITS,
    {
      id: 'u-xmas',
      profile_id: 'p-1',
      code: 'GET3-FEST-XMAS',
      title: 'Christmas Special',
      unit_type: 'festivity',
      term: 1,
      season_tag: 'christmas',
      sort_order: 10,
      paired_unit_code: null,
      created_at: '2026-09-01T00:00:00Z',
      updated_at: '2026-09-01T00:00:00Z',
      items: [
        {
          ...SAMPLE_UNITS[0].items[0],
          id: 'i-xmas',
          unit_id: 'u-xmas',
          code: 'GET3-XMAS-VOC-01',
          title: 'Christmas traditions',
        },
      ],
    },
    {
      id: 'u-summer',
      profile_id: 'p-1',
      code: 'GET3-SUMMER-REVIEW',
      title: 'Summer Vacation Review',
      unit_type: 'summer_review',
      term: 4,
      season_tag: 'summer',
      sort_order: 20,
      paired_unit_code: null,
      created_at: '2026-09-01T00:00:00Z',
      updated_at: '2026-09-01T00:00:00Z',
      items: [
        {
          ...SAMPLE_UNITS[0].items[0],
          id: 'i-summer',
          unit_id: 'u-summer',
          code: 'GET3-SUM-REV-01',
          title: 'Full-year review pack',
        },
      ],
    },
  ];

  assert.deepEqual(countItemsByUnitType(seasonalUnits), {
    all: 4,
    book: 1,
    bridging: 1,
    phonics: 0,
    festivity: 1,
    summer_review: 1,
  });

  const t1Christmas = filterCurriculumTree(seasonalUnits, {
    unitType: 'all',
    term: 1,
    seasonSubFilter: 'christmas',
    searchQuery: '',
  });
  assert.equal(t1Christmas.length, 1);
  assert.equal(t1Christmas[0].code, 'GET3-FEST-XMAS');

  const t1Regular = filterCurriculumTree(seasonalUnits, {
    unitType: 'all',
    term: 1,
    seasonSubFilter: 'regular',
    searchQuery: '',
  });
  assert.equal(t1Regular.length, 1);
  assert.equal(t1Regular[0].code, 'GET3-U4');

  const summerOnly = filterCurriculumTree(seasonalUnits, {
    unitType: 'all',
    term: 4,
    searchQuery: '',
  });
  assert.equal(summerOnly.length, 1);
  assert.equal(summerOnly[0].code, 'GET3-SUMMER-REVIEW');

  // Dynamic nested festivity tabs (Halloween + Christmas in T1, Carnival + Easter in T2, custom Diwali in T3)
  const multiFestivityUnits: CurriculumUnitTree[] = [
    ...seasonalUnits,
    {
      id: 'u-halloween',
      profile_id: 'p-1',
      code: 'GET4-FEST-HALLOWEEN',
      title: 'Halloween Special',
      unit_type: 'festivity',
      term: 1,
      season_tag: null, // Intentionally missing to verify automatic inference
      sort_order: 8,
      paired_unit_code: null,
      created_at: '2026-09-01T00:00:00Z',
      updated_at: '2026-09-01T00:00:00Z',
      items: [
        {
          ...SAMPLE_UNITS[0].items[0],
          id: 'i-hal',
          unit_id: 'u-halloween',
          code: 'GET4-HAL-VOC',
          title: 'Spooky Halloween Vocabulary',
        },
      ],
    },
    {
      id: 'u-carnival',
      profile_id: 'p-1',
      code: 'GET4-FEST-CARNIVAL',
      title: 'Carnival Masks & Costumes',
      unit_type: 'festivity',
      term: 2,
      season_tag: 'carnival',
      sort_order: 12,
      paired_unit_code: null,
      created_at: '2026-09-01T00:00:00Z',
      updated_at: '2026-09-01T00:00:00Z',
      items: [
        {
          ...SAMPLE_UNITS[0].items[0],
          id: 'i-carn',
          unit_id: 'u-carnival',
          code: 'GET4-CARN-VOC',
          title: 'Carnival costumes',
        },
      ],
    },
    {
      id: 'u-diwali',
      profile_id: 'p-1',
      code: 'GET4-FEST-DIWALI',
      title: 'Diwali Festival of Lights',
      unit_type: 'festivity',
      term: 3,
      season_tag: 'diwali',
      sort_order: 15,
      paired_unit_code: null,
      created_at: '2026-09-01T00:00:00Z',
      updated_at: '2026-09-01T00:00:00Z',
      items: [
        {
          ...SAMPLE_UNITS[0].items[0],
          id: 'i-diwali',
          unit_id: 'u-diwali',
          code: 'GET4-DIWALI-VOC',
          title: 'Diwali lamps & traditions',
        },
      ],
    },
  ];

  assert.equal(resolveUnitSeasonTag(multiFestivityUnits[4]), 'halloween');

  const t1Tabs = getTermNestedFestivities(multiFestivityUnits, 1);
  assert.deepEqual(
    t1Tabs.map((t) => [t.tag, t.count]),
    [
      ['halloween', 1],
      ['christmas', 1],
    ],
  );

  const t2Tabs = getTermNestedFestivities(multiFestivityUnits, 2);
  assert.deepEqual(
    t2Tabs.map((t) => [t.tag, t.count]),
    [
      ['carnival', 1],
      ['easter', 0],
    ],
  );

  const t3Tabs = getTermNestedFestivities(multiFestivityUnits, 3);
  assert.deepEqual(
    t3Tabs.map((t) => [t.tag, t.count]),
    [['diwali', 1]],
  );

  const t1Halloween = filterCurriculumTree(multiFestivityUnits, {
    unitType: 'all',
    term: 1,
    seasonSubFilter: 'halloween',
    searchQuery: '',
  });
  assert.equal(t1Halloween.length, 1);
  assert.equal(t1Halloween[0].code, 'GET4-FEST-HALLOWEEN');

  const t3Diwali = filterCurriculumTree(multiFestivityUnits, {
    unitType: 'all',
    term: 3,
    seasonSubFilter: 'diwali',
    searchQuery: '',
  });
  assert.equal(t3Diwali.length, 1);
  assert.equal(t3Diwali[0].code, 'GET4-FEST-DIWALI');
});

test('optimistic band update and rollback helpers preserve immutability', () => {
  const students: CourseRosterStudent[] = [
    {
      enrollment_id: 'e-1',
      course_id: 'c-1',
      student_id: 's-1',
      first_name: 'Alice',
      full_name: 'Alice Demo',
      status: 'active',
      learning_band: 'core',
      updated_at: '2026-09-01T00:00:00Z',
    },
    {
      enrollment_id: 'e-2',
      course_id: 'c-1',
      student_id: 's-2',
      first_name: 'Bruno',
      full_name: 'Bruno Demo',
      status: 'active',
      learning_band: 'plus',
      updated_at: '2026-09-01T00:00:00Z',
    },
  ];

  const { updated, previousBand } = applyOptimisticBand(students, 's-1', 'support');
  assert.equal(previousBand, 'core');
  assert.equal(updated[0].learning_band, 'support');
  assert.equal(students[0].learning_band, 'core'); // original not mutated
  assert.deepEqual(countBandDistribution(updated), {
    support: 1,
    core: 0,
    plus: 1,
  });

  const reverted = revertOptimisticBand(updated, 's-1', 'core');
  assert.equal(reverted[0].learning_band, 'core');
});

// ---------------------------------------------------------------------------
// 3. HttpHomeworkApiClient Contract & Error Handling
// ---------------------------------------------------------------------------

test('HttpHomeworkApiClient calls exact HW-BE-02 routes with Bearer token and parses errors', async () => {
  const calls: Array<{ url: string; method: string; auth: string | null; body?: string }> = [];

  const mockFetch: typeof fetch = async (input, init) => {
    const url = String(input);
    const headers = (init?.headers ?? {}) as Record<string, string>;
    calls.push({
      url,
      method: init?.method ?? 'GET',
      auth: headers.Authorization ?? null,
      body: typeof init?.body === 'string' ? init.body : undefined,
    });

    if (url.endsWith('/publish')) {
      return new Response(
        JSON.stringify({
          detail: {
            error_code: 'WEEKLY_LOG_EMPTY_ITEMS',
            message: 'Debe seleccionar al menos un ítem curricular.',
            details: {},
          },
        }),
        { status: 409, headers: { 'content-type': 'application/json' } },
      );
    }

    return new Response(JSON.stringify([]), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    });
  };

  const client = new HttpHomeworkApiClient({
    baseUrl: 'http://localhost:8000/',
    getToken: () => 'jwt-test-token',
    fetchImpl: mockFetch,
  });

  await client.listProfiles();
  await client.getProfileTree('prof-1', 'course-1');
  await client.getCourseRoster('course-1');
  await client.updateStudentBand('course-1', 'stu-1', { learning_band: 'support' });
  await client.listWeeklyLogs('course-1');

  await assert.rejects(
    () => client.publishWeeklyLog('log-1'),
    (err: unknown) => {
      assert.ok(err instanceof HomeworkApiError);
      assert.equal(err.status, 409);
      assert.equal(err.errorCode, 'WEEKLY_LOG_EMPTY_ITEMS');
      assert.match(err.message, /al menos un ítem/i);
      return true;
    },
  );

  assert.equal(calls[0].url, 'http://localhost:8000/api/v1/homework/curriculum/profiles');
  assert.equal(calls[0].auth, 'Bearer jwt-test-token');
  assert.equal(
    calls[1].url,
    'http://localhost:8000/api/v1/homework/curriculum/profiles/prof-1/tree?course_id=course-1',
  );
  assert.equal(calls[2].url, 'http://localhost:8000/api/v1/homework/courses/course-1/roster');
  assert.equal(calls[3].method, 'PATCH');
  assert.equal(
    calls[3].url,
    'http://localhost:8000/api/v1/homework/courses/course-1/enrollments/stu-1/band',
  );
  assert.equal(calls[3].body, JSON.stringify({ learning_band: 'support' }));
  assert.equal(
    calls[4].url,
    'http://localhost:8000/api/v1/homework/weekly-logs?course_id=course-1',
  );

  // Fallback status error parsing
  const err403 = parseHomeworkApiError(403, null);
  assert.equal(err403.status, 403);
  assert.equal(err403.errorCode, 'FORBIDDEN');
});

// ---------------------------------------------------------------------------
// 4. DevPreviewHomeworkApiClient Full Workflow & Guards
// ---------------------------------------------------------------------------

test('DevPreviewHomeworkApiClient enforces duplicate week and empty publish guards', async () => {
  const client = new DevPreviewHomeworkApiClient();
  const courses = await client.listTeacherCourses();
  assert.ok(courses.length >= 1);
  const course = courses[0];

  const profiles = await client.listProfiles();
  assert.equal(profiles[0].code, 'GET_3');

  const tree = await client.getProfileTree(profiles[0].id, course.id);
  const firstItem = tree.units[0].items[0];
  assert.ok(firstItem.covered_weeks.length >= 1);

  // Empty draft -> publish rejected with 409
  const draft = await client.createWeeklyLog({
    course_id: course.id,
    week_start_date: '2026-10-19',
    curriculum_item_ids: [],
    teacher_notes: null,
  });
  await assert.rejects(
    () => client.publishWeeklyLog(draft.id),
    (err: unknown) =>
      err instanceof HomeworkApiError &&
      err.status === 409 &&
      err.errorCode === 'WEEKLY_LOG_EMPTY_ITEMS',
  );

  // Duplicate week rejected with 409
  await assert.rejects(
    () =>
      client.createWeeklyLog({
        course_id: course.id,
        week_start_date: '2026-10-19',
        curriculum_item_ids: [firstItem.id],
        teacher_notes: null,
      }),
    (err: unknown) =>
      err instanceof HomeworkApiError &&
      err.status === 409 &&
      err.errorCode === 'WEEKLY_LOG_ALREADY_EXISTS',
  );

  // Update items, publish, verify status & band update
  await client.updateWeeklyLog(draft.id, {
    curriculum_item_ids: [firstItem.id],
    teacher_notes: 'Focus on British English spelling',
  });
  const published = await client.publishWeeklyLog(draft.id);
  assert.equal(published.status, 'published');
  assert.ok(published.published_at);

  const roster = await client.getCourseRoster(course.id);
  const updatedBand = await client.updateStudentBand(
    course.id,
    roster.students[0].student_id,
    { learning_band: 'plus' },
  );
  assert.equal(updatedBand.learning_band, 'plus');
});

// ---------------------------------------------------------------------------
// 5. React Component Rendering & Privacy Disclaimer Checks
// ---------------------------------------------------------------------------

test('CurriculumUnitAccordion renders checkboxes and discreet "Ya visto en semana X" badge', () => {
  const html = renderToStaticMarkup(
    React.createElement(CurriculumUnitAccordion, {
      unit: SAMPLE_UNITS[0],
      isExpanded: true,
      onToggleExpand: () => undefined,
      selectedItemIds: new Set(['i-1']),
      onToggleItem: () => undefined,
      onToggleUnitItems: () => undefined,
      activeWeekStartDate: '2026-09-21',
    }),
  );

  assert.match(html, /GET3-U4/);
  assert.match(html, /Libro \/ Booklet/);
  assert.match(html, /Ya visto en semana 38 \(14 sep\)/);
  assert.match(html, /1 \/ 1/);
  assert.match(html, /Quitar unidad/);
});

test('PublishWeeklyLogModal renders confirmation summary, notes, and backend error alert', () => {
  const html = renderToStaticMarkup(
    React.createElement(PublishWeeklyLogModal, {
      isOpen: true,
      onClose: () => undefined,
      onConfirm: async () => undefined,
      courseName: 'GET3-MON-1740 — GET 3 Monday',
      weekStartDate: '2026-09-21',
      selectedItems: [SAMPLE_UNITS[0].items[0]],
      teacherNotes: "Insistir en mustn't vs don't have to",
      isSubmitting: false,
      errorMessage: 'El parte semanal ya se encuentra publicado.',
    }),
  );

  assert.match(html, /Confirmar publicación semanal/);
  assert.match(html, /GET3-U4-GRM-01/);
  assert.match(html, /Foco o error frecuente de esta semana/);
  assert.match(html, /El parte semanal ya se encuentra publicado\./);
});

test('CourseBandsDrawer renders explicit private teacher disclaimer', () => {
  const client = new DevPreviewHomeworkApiClient();
  const html = renderToStaticMarkup(
    React.createElement(
      ToastProvider,
      null,
      React.createElement(CourseBandsDrawer, {
        isOpen: true,
        onClose: () => undefined,
        courseId: '22222222-2222-4222-8222-222222222201',
        courseName: 'GET 3 Monday 17:40',
        apiClient: client,
      }),
    ),
  );

  assert.ok(html.includes(PRIVATE_BAND_DISCLAIMER));
  assert.match(html, /role="dialog"/);
  assert.match(html, /Bandas de aprendizaje del curso/);
});

test('WeeklyLogChecklistPage renders initial header, selectors, and Loading state cleanly', () => {
  const store = new Map<string, string>();
  const mockStorage: Storage = {
    get length() {
      return store.size;
    },
    clear: () => store.clear(),
    getItem: (key: string) => store.get(key) ?? null,
    key: (index: number) => Array.from(store.keys())[index] ?? null,
    removeItem: (key: string) => {
      store.delete(key);
    },
    setItem: (key: string, value: string) => {
      store.set(key, String(value));
    },
  };

  const originalStorage = (globalThis as { localStorage?: Storage }).localStorage;
  (globalThis as { localStorage?: Storage }).localStorage = mockStorage;
  try {
    const client = new DevPreviewHomeworkApiClient();
    const html = renderToStaticMarkup(
      React.createElement(
        MemoryRouter,
        { initialEntries: ['/homework'] },
        React.createElement(
          ToastProvider,
          null,
          React.createElement(
            AuthProvider,
            null,
            React.createElement(
              DataProvider,
              null,
              React.createElement(WeeklyLogChecklistPage, { apiClient: client }),
            ),
          ),
        ),
      ),
    );

    assert.match(html, /Deberes IA — Visto esta semana/);
    assert.match(html, /Seguimiento y Familias/);
    assert.match(html, /Bandas del curso/);
    assert.match(html, /Semana activa \(lunes\)/);
    assert.match(html, /Cargando catálogo curricular y parte semanal/);
  } finally {
    if (originalStorage === undefined) {
      delete (globalThis as { localStorage?: Storage }).localStorage;
    } else {
      (globalThis as { localStorage?: Storage }).localStorage = originalStorage;
    }
  }
});

test('Navigation and routing restrict "Deberes IA" (/homework) to admin and teacher roles only', () => {
  const sidebarSrc = fs.readFileSync(
    path.resolve(process.cwd(), 'src/components/layout/Sidebar.tsx'),
    'utf-8',
  );
  const routesSrc = fs.readFileSync(
    path.resolve(process.cwd(), 'src/routes/AppRoutes.tsx'),
    'utf-8',
  );

  const studentSectionStart = sidebarSrc.indexOf('const studentSections');
  const studentSectionEnd = sidebarSrc.indexOf('const sections =', studentSectionStart);
  assert.ok(studentSectionStart > 0 && studentSectionEnd > studentSectionStart);

  const studentSectionBlock = sidebarSrc.slice(studentSectionStart, studentSectionEnd);
  assert.ok(!studentSectionBlock.includes("to: '/homework'"));
  assert.ok(!studentSectionBlock.includes('Deberes IA'));
  assert.ok(studentSectionBlock.includes("to: '/student/homework'"));

  const beforeStudent = sidebarSrc.slice(0, studentSectionStart);
  const matches = beforeStudent.match(/Deberes IA/g) ?? [];
  assert.equal(matches.length, 2, 'Expected Deberes IA in both admin and teacher nav');

  assert.match(routesSrc, /path="homework"/);
  assert.match(routesSrc, /role === 'admin' \|\| role === 'teacher'/);
});

// ---------------------------------------------------------------------------
// 6. HW-AI-01 Closed-Archetype Exercise Type Contracts
// ---------------------------------------------------------------------------

test('HW-AI-01 ExerciseUnion enforces the exact 7 closed archetypes and rejects free_chat', () => {
  assert.equal(ALL_HOMEWORK_ARCHETYPES.length, 7);
  assert.equal(isHomeworkArchetype('multiple_choice'), true);
  assert.equal(isHomeworkArchetype('phonics_sound_match'), true);
  assert.equal(isHomeworkArchetype('free_chat'), false);

  const samplePack: HomeworkPackOutput = {
    pack_title: 'GET 3 Daily Practice',
    estimated_minutes: 8,
    model_used: 'gpt-4o-mini',
    prompt_version: 'hw_gen_v1.0',
    token_usage: {
      input_tokens: 800,
      output_tokens: 400,
      total_tokens: 1200,
      estimated_cost_eur: 0.001,
      estimated_cost_usd: 0.0011,
    },
    exercises: [
      {
        archetype: 'multiple_choice',
        exercise_id: 'ex-1',
        curriculum_item_code: 'GET3-U1-VOC-01',
        difficulty_band: 'core',
        prompt: 'Choose the right subject.',
        hint: 'Think about experiments.',
        positive_feedback: 'Well done!',
        audio_text: null,
        options: ['Science', 'Art'],
        correct_option_index: 0,
      },
      {
        archetype: 'short_text_cloze',
        exercise_id: 'ex-2',
        curriculum_item_code: 'GET3-BM4-RW-01',
        difficulty_band: 'plus',
        prompt: 'Complete with 1-3 words.',
        hint: 'Check the story.',
        positive_feedback: 'Brilliant!',
        audio_text: null,
        text: 'Marcus walked [1] breakfast.',
        gaps: [
          {
            gap_number: 1,
            options: null,
            accepted_answers: ['before'],
            max_words: 3,
          },
        ],
      },
    ],
  };

  const describeArchetype = (ex: ExerciseUnion): string => {
    switch (ex.archetype) {
      case 'multiple_choice':
        return `mc:${ex.options.length}`;
      case 'dialogue_response':
        return `dlg:${ex.speaker_name}`;
      case 'fill_blank_bank':
        return `fb:${ex.accepted_answers.length}`;
      case 'word_unscramble':
        return `wu:${ex.scrambled_tokens.length}`;
      case 'bucket_sort':
        return `bs:${ex.items.length}`;
      case 'short_text_cloze':
        return `cl:${ex.gaps.length}`;
      case 'phonics_sound_match':
        return `ph:${ex.target_phoneme}`;
    }
  };

  assert.deepEqual(samplePack.exercises.map(describeArchetype), ['mc:2', 'cl:1']);
});

// ---------------------------------------------------------------------------
// 7. HW-FE-02 Student Homework Player (Theme, API, Closed Cards & Routes)
// ---------------------------------------------------------------------------

test('resolvePlayerTheme adapts playful primary vs sober teen visual modes', () => {
  assert.equal(resolvePlayerTheme(6, 7), 'primary');
  assert.equal(resolvePlayerTheme(8, 10), 'primary');
  assert.equal(resolvePlayerTheme(12, 15), 'teen');
  assert.equal(resolvePlayerTheme(14, 17), 'teen');
});

test('HttpStudentHomeworkApiClient calls token and JWT session/answer endpoints', async () => {
  const calls: { url: string; method: string; auth: string | null }[] = [];
  const fakeFetch: typeof fetch = async (input, init) => {
    const headers = (init?.headers ?? {}) as Record<string, string>;
    calls.push({
      url: String(input),
      method: init?.method ?? 'GET',
      auth: headers.Authorization ?? null,
    });
    return new Response(
      JSON.stringify({
        student_first_name: 'Lucas',
        course_name: 'GET 3',
        level_code: 'GET_3',
        age_min: 8,
        age_max: 10,
        session_minutes_target: 10,
        week_start_date: '2026-10-05',
        active_day_index: 1,
        weekly_progress: [],
        gamification: {
          current_streak: 1,
          longest_streak: 1,
          total_stars: 5,
          badges: [],
        },
        active_pack: null,
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } },
    );
  };

  const client = new HttpStudentHomeworkApiClient({
    baseUrl: 'http://localhost:8000/api/v1',
    getToken: () => 'jwt-teen-token',
    fetchImpl: fakeFetch,
  });

  await client.getSessionByToken('magic-tok-123', 2);
  await client.getMySession();
  await client.submitAnswerByToken('magic-tok-123', {
    pack_id: 'p-1',
    exercise_id: 'ex-1',
    answer: { selected_option_index: 1 },
    response_time_ms: 1200,
  });
  await client.submitMyAnswer({
    pack_id: 'p-1',
    exercise_id: 'ex-1',
    answer: { answer_text: "mustn't" },
    response_time_ms: 900,
  });

  assert.equal(calls.length, 4);
  assert.equal(
    calls[0].url,
    'http://localhost:8000/api/v1/homework/session/magic-tok-123?day_index=2',
  );
  assert.equal(calls[0].auth, null);
  assert.equal(calls[1].url, 'http://localhost:8000/api/v1/homework/my-session');
  assert.equal(calls[1].auth, 'Bearer jwt-teen-token');
  assert.equal(
    calls[2].url,
    'http://localhost:8000/api/v1/homework/session/magic-tok-123/answer',
  );
  assert.equal(
    calls[3].url,
    'http://localhost:8000/api/v1/homework/my-session/answer',
  );
  assert.equal(calls[3].auth, 'Bearer jwt-teen-token');
});

test('DevPreviewStudentHomeworkApiClient runs full 6-archetype flow with hints, stars & badges', async () => {
  const preview = new DevPreviewStudentHomeworkApiClient();
  const session = await preview.getSessionByToken('demo');
  assert.equal(session.student_first_name, 'Lucas');
  assert.equal(session.active_pack?.exercises.length, 6);
  assert.equal('learning_band' in session, false);

  const packId = session.active_pack!.id;

  // Ex 1 wrong attempt 1 -> hint + allow_retry=true, no revealed answer
  const r1Fail = await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-1',
    answer: { selected_option_index: 0 },
    response_time_ms: 1500,
  });
  assert.equal(r1Fail.is_correct, false);
  assert.equal(r1Fail.allow_retry, true);
  assert.ok(r1Fail.hint && r1Fail.hint.length > 0);
  assert.equal(r1Fail.correct_answer, null);

  // Ex 1 right attempt 2 -> unlocks "Sin rendirse"
  const r1Ok = await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-1',
    answer: { selected_option_index: 1 },
    response_time_ms: 1200,
  });
  assert.equal(r1Ok.is_correct, true);
  assert.ok(r1Ok.newly_unlocked_badges.includes('Sin rendirse'));

  // Complete remaining 5 archetypes
  await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-2',
    answer: { selected_option_index: 0 },
    response_time_ms: 1000,
  });
  await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-3',
    answer: { answer_text: 'must not' },
    response_time_ms: 1000,
  });
  await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-4',
    answer: { ordered_tokens: ['Can I', 'have', 'some', 'crisps,', 'please?'] },
    response_time_ms: 1000,
  });
  await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-5',
    answer: {
      assignments: {
        'Shout in the library': 'A',
        'Wear a uniform on Sunday': 'B',
        'Touch the hot cooker': 'A',
      },
    },
    response_time_ms: 1000,
  });
  const finalRes = await preview.submitAnswerByToken('demo', {
    pack_id: packId,
    exercise_id: 'demo-ex-6',
    answer: { gap_answers: { '1': 'went', '2': 'a small dog' } },
    response_time_ms: 1000,
  });

  assert.equal(finalRes.is_correct, true);
  assert.equal(finalRes.pack_completed, true);
  assert.equal(finalRes.gamification.current_streak, 3);
  assert.ok(finalRes.newly_unlocked_badges.includes('3 días seguidos'));
});

test('all closed archetype cards and HomeworkPlayerPage render cleanly with zero free chat', async () => {
  const preview = new DevPreviewStudentHomeworkApiClient();
  const session = await preview.getSessionByToken('demo');
  const exercises = session.active_pack!.exercises;
  const noop = () => undefined;

  const cardHtmlParts = [
    renderToStaticMarkup(
      React.createElement(MultipleChoiceCard, {
        exercise: exercises[0] as Extract<typeof exercises[number], { archetype: 'multiple_choice' }>,
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
    renderToStaticMarkup(
      React.createElement(DialogueResponseCard, {
        exercise: exercises[1] as Extract<typeof exercises[number], { archetype: 'dialogue_response' }>,
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
    renderToStaticMarkup(
      React.createElement(FillBlankBankCard, {
        exercise: exercises[2] as Extract<typeof exercises[number], { archetype: 'fill_blank_bank' }>,
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
    renderToStaticMarkup(
      React.createElement(WordUnscrambleCard, {
        exercise: exercises[3] as Extract<typeof exercises[number], { archetype: 'word_unscramble' }>,
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
    renderToStaticMarkup(
      React.createElement(BucketSortCard, {
        exercise: exercises[4] as Extract<typeof exercises[number], { archetype: 'bucket_sort' }>,
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
    renderToStaticMarkup(
      React.createElement(ShortTextClozeCard, {
        exercise: exercises[5] as Extract<typeof exercises[number], { archetype: 'short_text_cloze' }>,
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
    renderToStaticMarkup(
      React.createElement(PhonicsSoundMatchCard, {
        exercise: {
          archetype: 'phonics_sound_match',
          exercise_id: 'ph-1',
          curriculum_item_code: 'GET1-PHON-SH',
          prompt: "Pick the 'sh' word.",
          audio_text: 'shop',
          target_phoneme: '/ʃ/',
          audio_asset_key: 'phonics/sh.mp3',
          options: ['shop', 'cat'],
        },
        theme: 'primary',
        disabled: false,
        submitting: false,
        result: null,
        onSubmit: noop,
      }),
    ),
  ];

  for (const html of cardHtmlParts) {
    assert.ok(html.length > 50);
    assert.equal(html.includes('<textarea'), false);
    assert.equal(html.includes('learning_band'), false);
  }
  assert.match(cardHtmlParts[1], /Shopkeeper/);
  assert.match(cardHtmlParts[4], /Caja A/);
  assert.match(cardHtmlParts[5], /Hueco \[1\]/);

  // Welcome screen for Primary theme
  const welcomeHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/hw/demo'] },
      React.createElement(HomeworkPlayerPage, {
        mode: 'token',
        tokenOverride: 'demo',
        apiClient: preview,
        initialSession: session,
      }),
    ),
  );
  assert.match(welcomeHtml, /data-player-theme="primary"/);
  assert.match(welcomeHtml, /Empezar mis 10 minutos de hoy/);
  assert.match(welcomeHtml, /¡Hola, Lucas!/);

  // Completed mission screen for Teen theme
  const completedTeenSession: StudentHomeworkSessionResponse = {
    ...session,
    student_first_name: 'Alex',
    age_min: 13,
    age_max: 16,
    active_pack: {
      ...session.active_pack!,
      status: 'completed',
    },
  };
  const completedHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/student/homework'] },
      React.createElement(HomeworkPlayerPage, {
        mode: 'jwt',
        apiClient: preview,
        initialSession: completedTeenSession,
      }),
    ),
  );
  assert.match(completedHtml, /data-player-theme="teen"/);
  assert.ok(completedHtml.includes(DAILY_MISSION_COMPLETE_MESSAGE));

  // Verify AppRoutes registers both public /hw/:token and /student/homework
  const routesSource = fs.readFileSync(
    path.resolve(process.cwd(), 'src/routes/AppRoutes.tsx'),
    'utf-8',
  );
  assert.match(routesSource, /path="\/hw\/:token"/);
  assert.match(routesSource, /path="student\/homework"/);

  // Temporary previous-days feature flag: Mon..Wed clickable on Wednesday, Thu..Fri locked
  const wednesdaySession: StudentHomeworkSessionResponse = {
    ...session,
    active_day_index: 3,
    weekly_progress: [
      {
        day_index: 1,
        target_date: '2026-12-07',
        pack_type: 'daily',
        status: 'ready',
        completed_at: null,
      },
      {
        day_index: 2,
        target_date: '2026-12-08',
        pack_type: 'daily',
        status: 'not_generated',
        completed_at: null,
      },
      {
        day_index: 3,
        target_date: '2026-12-09',
        pack_type: 'daily',
        status: 'ready',
        completed_at: null,
      },
      {
        day_index: 4,
        target_date: '2026-12-10',
        pack_type: 'daily',
        status: 'not_generated',
        completed_at: null,
      },
      {
        day_index: 5,
        target_date: '2026-12-11',
        pack_type: 'friday_quiz',
        status: 'not_generated',
        completed_at: null,
      },
    ],
  };
  const prevDaysEnabledHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/student/homework'] },
      React.createElement(HomeworkPlayerPage, {
        mode: 'jwt',
        apiClient: preview,
        initialSession: wednesdaySession,
        allowPreviousDays: true,
      }),
    ),
  );
  assert.match(prevDaysEnabledHtml, /aria-label="Lunes \(pendiente, pulsar para hacer\)"/);
  assert.match(prevDaysEnabledHtml, /aria-label="Martes \(pendiente, pulsar para hacer\)"/);
  assert.match(prevDaysEnabledHtml, /aria-label="Miércoles \(hoy\)"/);
  assert.doesNotMatch(prevDaysEnabledHtml, /aria-label="Jueves/);
  assert.doesNotMatch(prevDaysEnabledHtml, /aria-label="Viernes/);

  const prevDaysDisabledHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/student/homework'] },
      React.createElement(HomeworkPlayerPage, {
        mode: 'jwt',
        apiClient: preview,
        initialSession: wednesdaySession,
        allowPreviousDays: false,
      }),
    ),
  );
  assert.doesNotMatch(prevDaysDisabledHtml, /aria-label="Lunes/);
});

// ---------------------------------------------------------------------------
// 8. HW-FE-03 Teacher Monitoring Dashboard, Mirror View & Public Family Report
// ---------------------------------------------------------------------------

test('HttpHomeworkMonitoringApiClient calls all 8 HW-BE-06 endpoints with proper auth', async () => {
  const calls: { url: string; method: string; auth: string | null }[] = [];
  const fakeFetch: typeof fetch = async (input, init) => {
    const headers = (init?.headers ?? {}) as Record<string, string>;
    calls.push({
      url: String(input),
      method: init?.method ?? 'GET',
      auth: headers.Authorization ?? null,
    });
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  };

  const client = new HttpHomeworkMonitoringApiClient({
    baseUrl: 'http://localhost:8000/api/v1',
    getToken: () => 'jwt-teacher-token',
    fetchImpl: fakeFetch,
  });

  await client.getCourseDashboard('course-1', 'log-1');
  await client.getStudentMirror('course-1', 'student-1', 'log-1');
  await client.listAlerts({ courseId: 'course-1', includeResolved: true });
  await client.resolveAlert('alert-1');
  await client.listFamilySummaries({ courseId: 'course-1', weeklyLogId: 'log-1' });
  await client.updateFamilySummary('sum-1', {
    teacher_edited_json: {
      what_we_worked_on: 'A',
      effort_and_consistency: 'B',
      strengths_and_next_steps: 'C',
      home_tip_2min: 'D',
    },
    status: 'approved',
  });
  await client.sendFamilySummary('sum-1', { recipient_email: 'parent@example.com' });
  await client.getPublicFamilyReport('share-tok-123');

  assert.equal(calls.length, 8);
  assert.equal(
    calls[0].url,
    'http://localhost:8000/api/v1/homework/courses/course-1/dashboard?weekly_log_id=log-1',
  );
  assert.equal(calls[0].auth, 'Bearer jwt-teacher-token');
  assert.equal(
    calls[1].url,
    'http://localhost:8000/api/v1/homework/courses/course-1/students/student-1/mirror?weekly_log_id=log-1',
  );
  assert.equal(
    calls[2].url,
    'http://localhost:8000/api/v1/homework/alerts?course_id=course-1&include_resolved=true',
  );
  assert.equal(
    calls[3].url,
    'http://localhost:8000/api/v1/homework/alerts/alert-1/resolve',
  );
  assert.equal(calls[3].method, 'PATCH');
  assert.equal(
    calls[4].url,
    'http://localhost:8000/api/v1/homework/family-summaries?course_id=course-1&weekly_log_id=log-1',
  );
  assert.equal(
    calls[5].url,
    'http://localhost:8000/api/v1/homework/family-summaries/sum-1',
  );
  assert.equal(calls[5].method, 'PATCH');
  assert.equal(
    calls[6].url,
    'http://localhost:8000/api/v1/homework/family-summaries/sum-1/send',
  );
  assert.equal(calls[6].method, 'POST');
  assert.equal(
    calls[7].url,
    'http://localhost:8000/api/v1/homework/family-report/share-tok-123',
  );
  assert.equal(calls[7].auth, null);
});

test('DevPreviewHomeworkMonitoringApiClient resolves alerts, preserves immutable AI summary, and tracks report opens', async () => {
  const preview = new DevPreviewHomeworkMonitoringApiClient();
  const dashboard = await preview.getCourseDashboard('course-demo');
  assert.equal(dashboard.students.length, 3);
  assert.ok(dashboard.alerts.length >= 2);

  // Resolve an alert
  const alertId = dashboard.alerts[0].id;
  const resolved = await preview.resolveAlert(alertId);
  assert.ok(resolved.resolved_at !== null);
  const refreshedDash = await preview.getCourseDashboard('course-demo');
  assert.equal(
    refreshedDash.alerts.some((a) => a.id === alertId),
    false,
  );

  // Edit summary & verify original AI summary_json remains immutable
  const summaries = await preview.listFamilySummaries({ courseId: 'course-demo' });
  const first = summaries[0];
  const originalWorkedOn = first.summary_json.what_we_worked_on;
  const edited = await preview.updateFamilySummary(first.id, {
    teacher_edited_json: {
      ...first.effective_summary,
      what_we_worked_on: 'Editado por la docente para la familia.',
    },
    status: 'approved',
  });
  assert.equal(edited.status, 'approved');
  assert.equal(edited.summary_json.what_we_worked_on, originalWorkedOn);
  assert.equal(
    edited.effective_summary.what_we_worked_on,
    'Editado por la docente para la familia.',
  );

  // Send summary -> returns share_url + WhatsApp fallback text
  const sent = await preview.sendFamilySummary(first.id, {
    recipient_email: 'familia.demo@example.com',
  });
  assert.equal(sent.summary.status, 'sent');
  assert.match(sent.share_url, /\/family-report\//);
  assert.match(sent.whatsapp_text, /Resumen semanal/);

  // Public family report increments open_count and exposes zero band/PII
  const publicReport = await preview.getPublicFamilyReport('demo');
  assert.equal(publicReport.student_first_name, 'Lucas');
  assert.equal('learning_band' in publicReport, false);
  assert.ok(publicReport.open_count >= 1);
  const summariesAfterOpen = await preview.listFamilySummaries({
    courseId: 'course-demo',
  });
  assert.ok(summariesAfterOpen[0].open_count >= publicReport.open_count);
});

test('HW-FE-03 Dashboard, Mirror Drawer, FamilySummariesTab & public FamilyReportPage render cleanly without PII/band leaks', async () => {
  const preview = new DevPreviewHomeworkMonitoringApiClient();
  const dashboard = await preview.getCourseDashboard('course-demo');
  const summaries = await preview.listFamilySummaries({ courseId: 'course-demo' });
  const mirror = await preview.getStudentMirror(
    'course-demo',
    dashboard.students[0].student_id,
  );
  const publicReport = await preview.getPublicFamilyReport('demo');

  // 1. Teacher Course Dashboard
  const dashHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/homework/dashboard'] },
      React.createElement(HomeworkCourseDashboardPage, {
        courseId: dashboard.course_id,
        apiClient: preview,
        initialDashboard: dashboard,
        initialSummaries: summaries,
      }),
    ),
  );
  assert.match(dashHtml, /Seguimiento Semanal y Familias \(Deberes IA\)/);
  assert.match(dashHtml, /Alertas activas/);
  assert.match(dashHtml, /Marcar como vista/);
  assert.match(dashHtml, /Copiar enlace semanal/);
  assert.match(dashHtml, /Vista Espejo/);
  assert.match(dashHtml, /Resúmenes para familias/);

  // 2. Student Mirror Drawer
  const mirrorHtml = renderToStaticMarkup(
    React.createElement(StudentMirrorDrawer, {
      isOpen: true,
      loading: false,
      error: null,
      mirror,
      onClose: () => undefined,
    }),
  );
  assert.match(mirrorHtml, /Vista Espejo/);
  assert.match(mirrorHtml, /Banda privada/);
  assert.match(mirrorHtml, /Dominio SRS por concepto/);
  assert.match(mirrorHtml, /Reforzar/);
  assert.match(mirrorHtml, /En progreso/);
  assert.match(mirrorHtml, /Dominado/);
  assert.match(mirrorHtml, /Intento 1/);
  assert.match(mirrorHtml, /Intento 2/);
  assert.match(mirrorHtml, /Pista \(mostrada tras 1º fallo\):/);

  // 3. Family Summaries Tab
  const familyTabHtml = renderToStaticMarkup(
    React.createElement(FamilySummariesTab, {
      summaries,
      onSaveEdit: async () => undefined,
      onSendSummary: async () => ({
        summary: summaries[0],
        share_token: 'demo',
        share_url: '/family-report/demo',
        whatsapp_text: 'Resumen semanal',
        email_sent: false,
        delivery_channel: 'mock',
        delivery_detail: 'Mock',
      }),
    }),
  );
  assert.match(familyTabHtml, /Abierto por la familia/);
  assert.match(familyTabHtml, /Enviar por email/);
  assert.match(familyTabHtml, /Copiar texto para WhatsApp/);

  // 4. Public Mobile-First Family Report (/family-report/:token)
  const reportHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/family-report/demo'] },
      React.createElement(FamilyReportPage, {
        tokenOverride: 'demo',
        apiClient: preview,
        initialReport: publicReport,
      }),
    ),
  );
  assert.match(reportHtml, /Get Idiomas/);
  assert.match(reportHtml, /Semana de Lucas/);
  assert.match(reportHtml, /Qué hemos trabajado esta semana/);
  assert.match(reportHtml, /Esfuerzo y constancia/);
  assert.match(reportHtml, /Fortalezas y próximos pasos/);
  assert.match(reportHtml, /Idea de 2 minutos en casa/);
  assert.match(reportHtml, /5\/5/);
  assert.match(reportHtml, /90%/);
  // Strict privacy checks: zero learning_band, zero surname/email PII
  assert.equal(reportHtml.includes('learning_band'), false);
  assert.equal(reportHtml.includes('Banda privada'), false);
  assert.equal(reportHtml.includes('Martín'), false);
  assert.equal(reportHtml.includes('@'), false);

  // 5. Verify AppRoutes & Sidebar RBAC for HW-FE-03 routes
  const routesSource = fs.readFileSync(
    path.resolve(process.cwd(), 'src/routes/AppRoutes.tsx'),
    'utf-8',
  );
  const sidebarSource = fs.readFileSync(
    path.resolve(process.cwd(), 'src/components/layout/Sidebar.tsx'),
    'utf-8',
  );
  assert.match(routesSource, /path="\/family-report\/:token"/);
  assert.match(routesSource, /path="homework\/dashboard"/);
  const studentStart = sidebarSource.indexOf('const studentSections');
  const studentEnd = sidebarSource.indexOf('const sections =', studentStart);
  const studentBlock = sidebarSource.slice(studentStart, studentEnd);
  assert.equal(studentBlock.includes('/homework/dashboard'), false);
});

// ---------------------------------------------------------------------------
// 9. HW-DEMO-01 Real Auth, Backoffice & Prototype Cleanup Verification
// ---------------------------------------------------------------------------

test('HW-DEMO-01 removes DevRoleSwitcher and all prototype/demo controls from productive UI', async () => {
  const devSwitcherPath = path.resolve(
    process.cwd(),
    'src/components/layout/DevRoleSwitcher.tsx',
  );
  assert.equal(fs.existsSync(devSwitcherPath), false);

  const productiveFiles = [
    'src/App.tsx',
    'src/contexts/AuthContext.tsx',
    'src/routes/AppRoutes.tsx',
    'src/components/layout/AppLayout.tsx',
    'src/components/layout/Navbar.tsx',
    'src/components/layout/Sidebar.tsx',
    'src/features/auth/LoginPage.tsx',
    'src/features/users/UserManagementPage.tsx',
    'src/features/users/UserModal.tsx',
    'src/features/courses/CourseListPage.tsx',
    'src/features/courses/CourseModal.tsx',
    'src/features/homework/pages/WeeklyLogChecklistPage.tsx',
    'src/features/homework/pages/HomeworkCourseDashboardPage.tsx',
    'src/features/homework/pages/HomeworkPlayerPage.tsx',
    'src/features/homework/pages/FamilyReportPage.tsx',
  ];

  const forbiddenTokens = [
    'loginAsDemo',
    'switchUser',
    'Quick Demo Access',
    'Modo vista previa local',
    'Modo Preview local',
    'DevRoleSwitcher',
    'DEFAULT_PILOT_COURSE_ID',
  ];

  for (const relPath of productiveFiles) {
    const content = fs.readFileSync(path.resolve(process.cwd(), relPath), 'utf-8');
    for (const token of forbiddenTokens) {
      assert.equal(
        content.includes(token),
        false,
        `Forbidden prototype token "${token}" found in ${relPath}`,
      );
    }
  }

  // Verify HttpHomeworkMonitoringApiClient calls real weekly-link endpoint
  let capturedUrl = '';
  let capturedMethod = '';
  const fakeFetch: typeof fetch = async (input, init) => {
    capturedUrl = String(input);
    capturedMethod = init?.method ?? 'GET';
    return new Response(
      JSON.stringify({
        course_id: 'course-1',
        student_id: 'stu-1',
        weekly_log_id: 'log-1',
        token: 'real-tok-xyz',
        share_url: 'http://localhost:3000/hw/real-tok-xyz',
        expires_at: '2026-12-20T00:00:00Z',
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } },
    );
  };

  const client = new HttpHomeworkMonitoringApiClient({
    baseUrl: 'http://localhost:8000',
    getToken: () => 'jwt-teacher',
    fetchImpl: fakeFetch,
  });
  const res = await client.issueStudentWeeklyLink('course-1', 'stu-1', 'log-1');
  assert.equal(capturedMethod, 'POST');
  assert.equal(
    capturedUrl,
    'http://localhost:8000/api/v1/homework/courses/course-1/students/stu-1/weekly-link?weekly_log_id=log-1',
  );
  assert.equal(res.token, 'real-tok-xyz');
});

test('HW-FE-04 Curriculum Management UI, Draft Editor, Published Manual Editor, Upload Modal and ADMIN+TEACHER routing render cleanly', () => {
  const sidebarSrc = fs.readFileSync(
    path.resolve(process.cwd(), 'src/components/layout/Sidebar.tsx'),
    'utf-8',
  );
  const routesSrc = fs.readFileSync(
    path.resolve(process.cwd(), 'src/routes/AppRoutes.tsx'),
    'utf-8',
  );
  assert.match(sidebarSrc, /Currículos y Booklets/);
  assert.match(sidebarSrc, /\/curriculum/);
  const teacherSectionIdx = sidebarSrc.indexOf('const teacherSections');
  const studentSectionIdx = sidebarSrc.indexOf('const studentSections');
  const teacherSidebarSlice = sidebarSrc.slice(
    teacherSectionIdx,
    studentSectionIdx,
  );
  assert.match(teacherSidebarSlice, /Currículos y Booklets/);
  assert.match(teacherSidebarSlice, /\/curriculum/);
  assert.match(routesSrc, /path="curriculum"/);
  assert.match(routesSrc, /role === 'admin' \|\| role === 'teacher'/);

  const sampleJob: CurriculumIngestionJobDetail = {
    id: '11111111-1111-1111-1111-111111111111',
    job_id: '11111111-1111-1111-1111-111111111111',
    created_by: '22222222-2222-2222-2222-222222222222',
    created_by_name: 'Elena Directora',
    target_profile_code: 'GET_2',
    mode: 'update',
    status: 'ready_for_review',
    source_files_meta: [
      { filename: 'get2_booklet.pdf', size_bytes: 120000, doc_role: 'booklet' },
    ],
    draft_json: {
      schema_version: '1.0',
      profile: {
        code: 'GET_2',
        name: 'GET 2 (Team Up Now 2 + Pre-A1 Starters)',
        age_min: 7,
        age_max: 8,
        cefr_level: 'Pre-A1',
        session_minutes_target: 10,
        exercises_per_daily_pack: 7,
        exercises_per_friday_quiz: 10,
        allowed_archetypes: ['multiple_choice', 'fill_blank_bank'],
        band_defaults: {},
        tone_guidelines: 'British English.',
      },
      units: [
        {
          code: 'GET2-U1',
          title: 'Unit 1: Classroom',
          unit_type: 'book',
          term: 1,
          sort_order: 1,
          paired_unit_code: null,
          items: [
            {
              code: 'GET2-U1-V1',
              title: 'School Objects',
              item_type: 'vocabulary',
              target_content: { vocabulary: ['rubber', 'ruler'] },
              common_traps: ["Use 'rubber' in British English"],
              scaffolding_rules: {
                support: '3 options',
                core: '4 options',
                plus: 'Recall',
              },
              few_shot_examples: [{ archetype: 'multiple_choice' }],
              recycles_item_codes: [],
              sort_order: 1,
            },
          ],
        },
      ],
    },
    extraction_summary: {
      total_files: 1,
      total_pages: 10,
      total_chars: 4200,
      suspected_scanned_pages: { 'get2_booklet.pdf': [2, 3] },
      total_pii_redacted: 2,
      pii_types: ['STUDENT_NAME'],
      files: [],
    },
    warnings_json: ['Páginas 2, 3 parecen escaneadas; revísalas manualmente.'],
    validation_errors: [],
    load_report_json: null,
    model_used: 'gemini-3-flash-preview',
    token_usage_json: null,
    error_message: null,
    diff_preview: {
      profile_code: 'GET_2',
      profile_action: 'updated',
      units_to_create: 0,
      units_to_update: 1,
      units_unchanged: 0,
      items_to_create: 0,
      items_to_update: 1,
      items_unchanged: 0,
      existing_unit_codes: ['GET2-U1'],
      existing_item_codes: ['GET2-U1-V1'],
      missing_existing_unit_codes: [],
      missing_existing_item_codes: [],
    },
    existing_unit_codes: ['GET2-U1'],
    existing_item_codes: ['GET2-U1-V1'],
    created_at: '2026-12-10T09:00:00Z',
    updated_at: '2026-12-10T09:01:00Z',
    published_at: null,
  };

  const noop = () => undefined;
  const pageHtml = renderToStaticMarkup(
    React.createElement(CurriculumManagementPage),
  );
  assert.match(pageHtml, /Currículos y Booklets/);
  assert.match(pageHtml, /Cargar Booklet \/ Planificación con IA/);
  assert.match(pageHtml, /Importar JSON/);

  const bannerHtml = renderToStaticMarkup(
    React.createElement(IngestionProgressBanner, {
      job: sampleJob,
      onJobUpdated: noop,
    }),
  );
  assert.match(bannerHtml, /Listo para revisar/);
  assert.match(bannerHtml, /gemini-3-flash-preview/);

  const editorHtml = renderToStaticMarkup(
    React.createElement(CurriculumDraftEditor, {
      job: sampleJob,
      onJobUpdated: noop,
      onPublished: noop,
    }),
  );
  assert.match(editorHtml, /Páginas 2, 3 parecen escaneadas/);
  assert.match(editorHtml, /GET2-U1/);
  assert.match(editorHtml, /En BD/);
  assert.match(editorHtml, /Publicar currículo en la plataforma/);

  const uploadHtml = renderToStaticMarkup(
    React.createElement(CurriculumUploadModal, {
      isOpen: true,
      existingProfile: null,
      onClose: noop,
      onJobCreated: noop,
    }),
  );
  assert.match(uploadHtml, /Cargar Booklet \/ Planificación con IA/);
  assert.match(uploadHtml, /Retención cero/);

  const publishedEditorPayload: CurriculumProfileEditorResponse = {
    profile_id: '99999999-9999-4999-8999-999999999999',
    seed_json: sampleJob.draft_json!,
    existing_unit_codes: ['GET2-U1'],
    existing_item_codes: ['GET2-U1-V1'],
    protected_unit_codes: ['GET2-U1'],
    protected_item_codes: ['GET2-U1-V1'],
    updated_at: '2026-12-17T21:00:00Z',
  };
  const manualEditorHtml = renderToStaticMarkup(
    React.createElement(PublishedCurriculumEditor, {
      editorData: publishedEditorPayload,
    }),
  );
  assert.match(manualEditorHtml, /Edición manual/);
  assert.match(manualEditorHtml, /Guardar cambios en el currículo/);
  assert.match(manualEditorHtml, /En uso/);
  assert.match(manualEditorHtml, /GET2-U1/);

  const packEditorHtml = renderToStaticMarkup(
    React.createElement(HomeworkPackEditorModal, {
      isOpen: true,
      pack: {
        id: 'pack-1',
        pack_title: 'Día 1 · Practice',
        estimated_minutes: 10,
        day_index: 1,
        target_date: '2026-12-14',
        pack_type: 'daily',
        band_snapshot: 'core',
        status: 'ready',
        student_full_name: 'Lucas Martín',
        weekly_log_id: 'log-1',
        exercises_json: [
          {
            exercise_id: 'ex_1',
            archetype: 'multiple_choice',
            curriculum_item_code: 'GET3-U1-V1',
            difficulty_band: 'core',
            prompt: 'You ___ run in the classroom.',
            hint: 'Prohibition rule.',
            options: ["mustn't", "don't have to"],
            correct_option_index: 0,
            positive_feedback: 'Great!',
          },
        ],
      },
      onClose: noop,
      onSave: async () => {
        throw new Error('noop');
      },
    }),
  );
  assert.match(packEditorHtml, /Revisar y editar ejercicios generados/);
  assert.match(packEditorHtml, /Guardar ejercicios/);
  assert.match(packEditorHtml, /Aplicar también a todos los alumnos de banda/);

  const previewHtml = renderToStaticMarkup(
    React.createElement(ExerciseTeacherPreview, {
      exercise: {
        exercise_id: 'ex_1',
        archetype: 'multiple_choice',
        curriculum_item_code: 'GET3-U1-V1',
        prompt: 'You ___ run in the classroom.',
        options: ["mustn't", "don't have to"],
        correct_option_index: 0,
      },
      index: 0,
    }),
  );
  assert.match(previewHtml, /You ___ run in the classroom\./);
  assert.match(previewHtml, /mustn&#x27;t/);
});

test('Exhaustive InteractiveTutorial covers all roles, chapters, buttons, and new workflows', () => {
  const teacherSteps = getTutorialStepsForRole('teacher');
  const adminSteps = getTutorialStepsForRole('admin');
  const superadminSteps = getTutorialStepsForRole('superadmin');
  const parentSteps = getTutorialStepsForRole('parent');
  const studentSteps = getTutorialStepsForRole('student');

  assert.ok(teacherSteps.length >= 15);
  assert.ok(adminSteps.length >= 18);
  assert.ok(superadminSteps.length >= 18);
  assert.ok(parentSteps.length >= 4);
  assert.ok(studentSteps.length >= 3);

  const teacherText = JSON.stringify(teacherSteps);
  assert.match(teacherText, /Toda la semana/);
  assert.match(teacherText, /Editar a mano/);
  assert.match(teacherText, /Ejercicios generados/);
  assert.match(teacherText, /Aplicar a toda la banda/);
  assert.match(teacherText, /Currículos y Booklets/);

  const tutorialHtml = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ['/homework'] },
      React.createElement(InteractiveTutorial, {
        isOpen: true,
        role: 'teacher',
        onClose: () => undefined,
      }),
    ),
  );
  assert.match(tutorialHtml, /1\. Flujo general/);
  assert.match(tutorialHtml, /Índice/);
  assert.match(tutorialHtml, /Paso 1 de/);
});

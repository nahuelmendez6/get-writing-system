import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
} from '../../homework/api/homeworkApi';
import type {
  CurriculumProfileSummary,
  CurriculumProfileTree,
} from '../../homework/types/homework';
import { resolveApiV1BaseUrl } from '../../../services/authApi';
import type {
  CurriculumDocumentRole,
  CurriculumIngestionJobDetail,
  CurriculumIngestionJobSummary,
  CurriculumIngestionMode,
  CurriculumIngestionPublishResponse,
  CurriculumJsonImportResponse,
  CurriculumProfileEditorResponse,
  CurriculumProfileManualUpdateResponse,
  CurriculumProfileSeed,
  CurriculumSeed,
} from '../types/curriculumIngest';

async function curriculumRequest<T>(
  path: string,
  init: RequestInit = {},
  isMultipart = false,
): Promise<T> {
  const baseUrl = resolveApiV1BaseUrl();
  const token = getStoredAccessToken();
  const headers: Record<string, string> = {
    Accept: 'application/json',
  };
  if (!isMultipart && init.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await globalThis.fetch(`${baseUrl}${path}`, {
      ...init,
      headers,
    });
  } catch {
    throw new HomeworkApiError(
      0,
      'NETWORK_ERROR',
      'No se pudo conectar con el servidor de Get Idiomas.',
    );
  }

  let parsedBody: unknown = null;
  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    try {
      parsedBody = await response.json();
    } catch {
      parsedBody = null;
    }
  }

  if (!response.ok) {
    throw parseHomeworkApiError(response.status, parsedBody);
  }

  return parsedBody as T;
}

export interface CreateIngestionJobPayload {
  files: { file: File; docRole: CurriculumDocumentRole }[];
  profileMetadata: CurriculumProfileSeed;
  mode?: CurriculumIngestionMode;
  additionalInstructions?: string;
  courseId?: string | null;
}

export const curriculumAdminApi = {
  listProfiles(): Promise<CurriculumProfileSummary[]> {
    return curriculumRequest<CurriculumProfileSummary[]>(
      '/homework/curriculum/profiles',
    );
  },

  getProfileTree(profileId: string): Promise<CurriculumProfileTree> {
    return curriculumRequest<CurriculumProfileTree>(
      `/homework/curriculum/profiles/${encodeURIComponent(profileId)}/tree`,
    );
  },

  exportProfileJson(profileId: string): Promise<CurriculumSeed> {
    return curriculumRequest<CurriculumSeed>(
      `/homework/curriculum/profiles/${encodeURIComponent(profileId)}/export-json`,
    );
  },

  getProfileForEdit(profileId: string): Promise<CurriculumProfileEditorResponse> {
    return curriculumRequest<CurriculumProfileEditorResponse>(
      `/homework/curriculum/profiles/${encodeURIComponent(profileId)}/editor`,
    );
  },

  updatePublishedProfile(
    profileId: string,
    seedJson: CurriculumSeed,
    deleteRemoved = true,
  ): Promise<CurriculumProfileManualUpdateResponse> {
    return curriculumRequest<CurriculumProfileManualUpdateResponse>(
      `/homework/curriculum/profiles/${encodeURIComponent(profileId)}`,
      {
        method: 'PUT',
        body: JSON.stringify({
          seed_json: seedJson,
          delete_removed: deleteRemoved,
        }),
      },
    );
  },

  assignCourseCurriculumProfile(
    courseId: string,
    curriculumProfileId: string | null,
  ): Promise<{ course_id: string; curriculum_profile_id: string | null }> {
    return curriculumRequest<{
      course_id: string;
      curriculum_profile_id: string | null;
    }>(`/homework/courses/${encodeURIComponent(courseId)}/curriculum-profile`, {
      method: 'PATCH',
      body: JSON.stringify({ curriculum_profile_id: curriculumProfileId }),
    });
  },

  createIngestionJob(
    payload: CreateIngestionJobPayload,
  ): Promise<CurriculumIngestionJobDetail> {
    const formData = new FormData();
    const roles: CurriculumDocumentRole[] = [];
    for (const item of payload.files) {
      formData.append('files', item.file, item.file.name);
      roles.push(item.docRole);
    }
    formData.append('profile_metadata', JSON.stringify(payload.profileMetadata));
    formData.append('doc_roles', JSON.stringify(roles));
    if (payload.mode) {
      formData.append('mode', payload.mode);
    }
    if (payload.additionalInstructions?.trim()) {
      formData.append(
        'additional_instructions',
        payload.additionalInstructions.trim(),
      );
    }
    if (payload.courseId) {
      formData.append('course_id', payload.courseId);
    }

    return curriculumRequest<CurriculumIngestionJobDetail>(
      '/homework/curriculum/ingest',
      {
        method: 'POST',
        body: formData,
      },
      true,
    );
  },

  listIngestionJobs(
    limit = 30,
    courseId?: string,
  ): Promise<CurriculumIngestionJobSummary[]> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (courseId) {
      params.set('course_id', courseId);
    }
    return curriculumRequest<CurriculumIngestionJobSummary[]>(
      `/homework/curriculum/ingest?${params.toString()}`,
    );
  },

  getIngestionJob(jobId: string): Promise<CurriculumIngestionJobDetail> {
    return curriculumRequest<CurriculumIngestionJobDetail>(
      `/homework/curriculum/ingest/${encodeURIComponent(jobId)}`,
    );
  },

  updateIngestionDraft(
    jobId: string,
    draftJson: CurriculumSeed,
  ): Promise<CurriculumIngestionJobDetail> {
    return curriculumRequest<CurriculumIngestionJobDetail>(
      `/homework/curriculum/ingest/${encodeURIComponent(jobId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify({ draft_json: draftJson }),
      },
    );
  },

  publishIngestionJob(
    jobId: string,
    courseId?: string,
  ): Promise<CurriculumIngestionPublishResponse> {
    const qs = courseId
      ? `?course_id=${encodeURIComponent(courseId)}`
      : '';
    return curriculumRequest<CurriculumIngestionPublishResponse>(
      `/homework/curriculum/ingest/${encodeURIComponent(jobId)}/publish${qs}`,
      {
        method: 'POST',
      },
    );
  },

  importSeedJson(
    seedJson: Record<string, unknown>,
    dryRun: boolean,
    courseId?: string,
  ): Promise<CurriculumJsonImportResponse> {
    return curriculumRequest<CurriculumJsonImportResponse>(
      '/homework/curriculum/import-json',
      {
        method: 'POST',
        body: JSON.stringify({
          seed_json: seedJson,
          dry_run: dryRun,
          ...(courseId ? { course_id: courseId } : {}),
        }),
      },
    );
  },
};

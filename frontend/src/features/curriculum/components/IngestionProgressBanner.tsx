import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Loader2,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { curriculumAdminApi } from '../api/curriculumAdminApi';
import type { CurriculumIngestionJobDetail } from '../types/curriculumIngest';

interface IngestionProgressBannerProps {
  job: CurriculumIngestionJobDetail;
  onJobUpdated: (updated: CurriculumIngestionJobDetail) => void;
  onRetryNewUpload?: () => void;
}

export const IngestionProgressBanner: React.FC<IngestionProgressBannerProps> = ({
  job,
  onJobUpdated,
  onRetryNewUpload,
}) => {
  const [pollError, setPollError] = useState<string | null>(null);
  const isActive = job.status === 'queued' || job.status === 'processing';

  useEffect(() => {
    if (!isActive) return;

    let cancelled = false;
    const timer = window.setInterval(async () => {
      try {
        const latest = await curriculumAdminApi.getIngestionJob(job.id);
        if (!cancelled) {
          setPollError(null);
          onJobUpdated(latest);
        }
      } catch (err) {
        if (!cancelled) {
          setPollError(
            err instanceof Error
              ? err.message
              : 'Error checking ingestion progress.',
          );
        }
      }
    }, 2000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [isActive, job.id, onJobUpdated]);

  if (job.status === 'queued') {
    return (
      <div className="rounded-2xl border border-sky-200 bg-sky-50/90 p-5 flex items-start gap-4 shadow-xs">
        <div className="w-10 h-10 rounded-xl bg-sky-600 text-white flex items-center justify-center flex-shrink-0">
          <Clock className="w-5 h-5 animate-pulse" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-bold text-sky-950">
            Queued for processing — {job.target_profile_code}
          </h3>
          <p className="text-xs text-sky-800 mt-1">
            We have received {job.source_files_meta.length} document(s). The
            ingestion worker will start in a few seconds and temporary files
            will be purged once finished.
          </p>
          {pollError && (
            <p className="text-xs text-rose-700 mt-2 font-medium">{pollError}</p>
          )}
        </div>
        <Loader2 className="w-5 h-5 text-sky-600 animate-spin flex-shrink-0" />
      </div>
    );
  }

  if (job.status === 'processing') {
    return (
      <div className="rounded-2xl border border-indigo-200 bg-indigo-50/90 p-5 flex items-start gap-4 shadow-xs">
        <div className="w-10 h-10 rounded-xl bg-[#0d3471] text-white flex items-center justify-center flex-shrink-0">
          <Sparkles className="w-5 h-5 animate-pulse" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-bold text-indigo-950">
            Extracting and structuring with AI — {job.target_profile_code}
          </h3>
          <p className="text-xs text-indigo-800 mt-1">
            Extracting text from PDF/DOCX, anonymising any student names (ZDR)
            and building units, items and scaffolding rules. This may take
            between 15 and 90 seconds for long booklets.
          </p>
          <div className="mt-3 h-1.5 w-full bg-indigo-200/80 rounded-full overflow-hidden">
            <div className="h-full w-2/3 bg-[#0d3471] rounded-full animate-pulse" />
          </div>
          {pollError && (
            <p className="text-xs text-rose-700 mt-2 font-medium">{pollError}</p>
          )}
        </div>
        <Loader2 className="w-5 h-5 text-[#0d3471] animate-spin flex-shrink-0" />
      </div>
    );
  }

  if (job.status === 'failed') {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 flex flex-col sm:flex-row sm:items-start gap-4 shadow-xs">
        <div className="w-10 h-10 rounded-xl bg-rose-600 text-white flex items-center justify-center flex-shrink-0">
          <AlertTriangle className="w-5 h-5" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-bold text-rose-950">
            Error during ingestion of {job.target_profile_code}
          </h3>
          <p className="text-xs text-rose-800 mt-1 break-words">
            {job.error_message ||
              'Could not complete extraction or generation of the curriculum draft.'}
          </p>
        </div>
        {onRetryNewUpload && (
          <button
            type="button"
            onClick={onRetryNewUpload}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-600 text-white hover:bg-rose-700 transition-colors cursor-pointer flex-shrink-0"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Retry upload
          </button>
        )}
      </div>
    );
  }

  if (job.status === 'published') {
    return (
      <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 flex items-center gap-3 shadow-xs">
        <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
        <div className="text-xs text-emerald-950">
          <span className="font-bold">Curriculum published to platform</span>{' '}
          {job.load_report_json && (
            <span className="text-emerald-800">
              — Units: +{job.load_report_json.units_created} created, ~
              {job.load_report_json.units_updated} updated | Items: +
              {job.load_report_json.items_created} created, ~
              {job.load_report_json.items_updated} updated.
            </span>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4 flex items-center justify-between gap-3 shadow-xs">
      <div className="flex items-center gap-3">
        <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
        <div>
          <p className="text-xs font-bold text-emerald-950">
            Ready to review — {job.target_profile_code}
          </p>
          <p className="text-[11px] text-emerald-800">
            {job.extraction_summary
              ? `${job.extraction_summary.total_files} file(s), ${job.extraction_summary.total_pages} pages processed, ${job.extraction_summary.total_pii_redacted} PII redactions.`
              : 'Review units, items and warnings before publishing to the platform.'}
          </p>
        </div>
      </div>
      {job.model_used && (
        <span className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-white text-emerald-900 border border-emerald-200">
          Model: {job.model_used}
        </span>
      )}
    </div>
  );
};

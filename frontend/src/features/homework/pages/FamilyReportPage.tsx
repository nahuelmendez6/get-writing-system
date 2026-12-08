import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  AlertCircle,
  BookOpen,
  CalendarCheck2,
  Flame,
  GraduationCap,
  HeartHandshake,
  Home,
  Loader2,
  Sparkles,
  Trophy,
} from 'lucide-react';
import { HomeworkApiError } from '../api/homeworkApi';
import {
  resolveMonitoringApiClient,
  type HomeworkMonitoringApiClient,
} from '../api/monitoringApi';
import type { PublicFamilyReportResponse } from '../types/monitoring';

export interface FamilyReportPageProps {
  tokenOverride?: string;
  apiClient?: HomeworkMonitoringApiClient;
  initialReport?: PublicFamilyReportResponse | null;
}

/**
 * Public mobile-first parent report page (/family-report/:token).
 * Optimized for < 5 second mobile reading with Get Idiomas branding.
 * Strictly zero PII (first name only) and zero learning_band exposure.
 */
export const FamilyReportPage: React.FC<FamilyReportPageProps> = ({
  tokenOverride,
  apiClient: injectedClient,
  initialReport = null,
}) => {
  const params = useParams<{ token?: string }>();
  const shareToken = tokenOverride ?? params.token ?? '';

  const client = useMemo<HomeworkMonitoringApiClient>(
    () => injectedClient ?? resolveMonitoringApiClient(shareToken),
    [injectedClient, shareToken],
  );

  const [report, setReport] = useState<PublicFamilyReportResponse | null>(
    initialReport,
  );
  const [loading, setLoading] = useState<boolean>(initialReport === null);
  const [error, setError] = useState<string | null>(null);

  const loadReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await client.getPublicFamilyReport(shareToken);
      setReport(data);
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No pudimos cargar el informe semanal en este momento.',
      );
    } finally {
      setLoading(false);
    }
  }, [client, shareToken]);

  useEffect(() => {
    if (initialReport !== null) {
      return;
    }
    void loadReport();
  }, [initialReport, loadReport]);

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 via-white to-sky-50/40">
      <div className="max-w-lg mx-auto px-4 py-6 sm:py-8 space-y-5">
        {/* Get Idiomas branding header */}
        <header className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-[#0d3471] text-white flex items-center justify-center shadow-xs flex-shrink-0">
            <GraduationCap className="w-6 h-6" />
          </div>
          <div>
            <p className="text-base font-extrabold text-slate-900 leading-tight">
              Get Idiomas
            </p>
            <p className="text-xs font-semibold text-[#0d3471]">
              Informe semanal para familias
            </p>
          </div>
        </header>

        {loading && (
          <div className="bg-white border border-slate-200 rounded-3xl p-8 text-center shadow-xs">
            <Loader2 className="w-8 h-8 text-[#0d3471] animate-spin mx-auto mb-2" />
            <p className="text-sm font-bold text-slate-700">
              Cargando el resumen semanal...
            </p>
          </div>
        )}

        {!loading && error && (
          <div className="bg-white border-2 border-rose-200 rounded-3xl p-6 text-center space-y-2 shadow-xs">
            <AlertCircle className="w-10 h-10 text-rose-500 mx-auto" />
            <h1 className="text-base font-bold text-slate-900">
              Enlace no disponible
            </h1>
            <p className="text-sm text-slate-600">{error}</p>
          </div>
        )}

        {!loading && !error && report && (
          <main className="space-y-4">
            {/* Hero summary card */}
            <section className="bg-[#0d3471] text-white rounded-3xl p-5 sm:p-6 shadow-md space-y-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-sky-200">
                  {report.level_name} · {report.week_label}
                </p>
                <h1 className="text-2xl font-extrabold mt-1">
                  Semana de {report.student_first_name}
                </h1>
              </div>

              <div className="grid grid-cols-3 gap-2.5">
                <div className="bg-white/10 backdrop-blur-xs rounded-2xl p-3 text-center">
                  <CalendarCheck2 className="w-5 h-5 text-emerald-300 mx-auto mb-1" />
                  <p className="text-lg font-black">{report.days_practiced}/5</p>
                  <p className="text-[11px] text-sky-100">Días practicados</p>
                </div>
                <div className="bg-white/10 backdrop-blur-xs rounded-2xl p-3 text-center">
                  <Flame className="w-5 h-5 text-amber-300 mx-auto mb-1" />
                  <p className="text-lg font-black">{report.current_streak}</p>
                  <p className="text-[11px] text-sky-100">Racha actual</p>
                </div>
                <div className="bg-white/10 backdrop-blur-xs rounded-2xl p-3 text-center">
                  <Trophy className="w-5 h-5 text-amber-300 mx-auto mb-1" />
                  <p className="text-lg font-black">
                    {report.friday_quiz_score !== null
                      ? `${Math.round(report.friday_quiz_score)}%`
                      : '—'}
                  </p>
                  <p className="text-[11px] text-sky-100">Mini-Quiz</p>
                </div>
              </div>
            </section>

            {/* 4 clear Spanish blocks */}
            <article className="bg-white border border-slate-200 rounded-2xl p-4 sm:p-5 shadow-2xs space-y-1.5">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-[#0d3471] flex items-center gap-1.5">
                <BookOpen className="w-4 h-4" />
                Qué hemos trabajado esta semana
              </h2>
              <p className="text-sm sm:text-base text-slate-800 leading-relaxed">
                {report.summary.what_we_worked_on}
              </p>
            </article>

            <article className="bg-white border border-slate-200 rounded-2xl p-4 sm:p-5 shadow-2xs space-y-1.5">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-emerald-700 flex items-center gap-1.5">
                <HeartHandshake className="w-4 h-4" />
                Esfuerzo y constancia
              </h2>
              <p className="text-sm sm:text-base text-slate-800 leading-relaxed">
                {report.summary.effort_and_consistency}
              </p>
            </article>

            <article className="bg-white border border-slate-200 rounded-2xl p-4 sm:p-5 shadow-2xs space-y-1.5">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-sky-700 flex items-center gap-1.5">
                <Sparkles className="w-4 h-4" />
                Fortalezas y próximos pasos
              </h2>
              <p className="text-sm sm:text-base text-slate-800 leading-relaxed">
                {report.summary.strengths_and_next_steps}
              </p>
            </article>

            <article className="bg-amber-50 border-2 border-amber-200 rounded-2xl p-4 sm:p-5 space-y-1.5">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-amber-900 flex items-center gap-1.5">
                <Home className="w-4 h-4" />
                Idea de 2 minutos en casa
              </h2>
              <p className="text-sm sm:text-base text-amber-950 font-semibold leading-relaxed">
                {report.summary.home_tip_2min}
              </p>
            </article>

            <footer className="text-center text-[11px] text-slate-400 pt-2">
              Get Idiomas · Deberes Inteligentes · Informe de solo lectura
            </footer>
          </main>
        )}
      </div>
    </div>
  );
};

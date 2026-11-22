import React from 'react';
import { Submission, Assignment } from '../../types';
import { Modal } from '../../components/ui/Modal';
import { Award, CheckCircle2, BookOpen, MessageSquare, Lightbulb, Sparkles, X } from 'lucide-react';
import { InteractiveTextAnnotator } from './InteractiveTextAnnotator';

interface StudentPreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  submission: Submission;
  assignment?: Assignment;
}

export const StudentPreviewModal: React.FC<StudentPreviewModalProps> = ({
  isOpen,
  onClose,
  submission,
  assignment,
}) => {
  const evalData = submission.evaluation;
  if (!evalData) return null;

  const totalMarks = (evalData.scores.content ?? 0) +
                     (evalData.scores.communicativeAchievement ?? 0) +
                     (evalData.scores.organisation ?? 0) +
                     (evalData.scores.language ?? 0);

  const isB2Passing = totalMarks >= 12;

  // Filter only accepted mistakes for the student view
  const acceptedMistakes = evalData.mistakes.filter(m => m.status !== 'rejected');

  return (
    <Modal isOpen={isOpen} onClose={onClose} maxWidth="4xl" title="Vista Previa: Lo que verá el alumno">
      <div className="space-y-6 max-h-[80vh] overflow-y-auto pr-2 pb-4">
        {/* Banner notification */}
        <div className="p-3 bg-blue-50 border border-blue-200 rounded-2xl flex items-center justify-between text-xs text-[#0d3471]">
          <div className="flex items-center gap-2">
            <span className="font-bold">Simulación de Vista de Alumno:</span>
            <span>Así se mostrará el informe de corrección una vez publicado.</span>
          </div>
          <span className="text-[10px] font-bold bg-[#0d3471] text-white px-2 py-0.5 rounded">
            Versión Final Estudiante
          </span>
        </div>

        {/* Official Cambridge Score Header Card */}
        <div className="p-6 rounded-3xl bg-slate-900 text-white shadow-lg space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-amber-400 block mb-1">
                Cambridge Assessment English • Informe Oficial
              </span>
              <h2 className="text-xl font-bold text-white">{submission.assignmentTitle}</h2>
              <p className="text-xs text-slate-300 mt-0.5">
                Alumno: <strong>{submission.studentName}</strong> • {submission.courseName}
              </p>
            </div>

            <div className="text-left sm:text-right bg-white/10 p-4 rounded-2xl border border-white/10">
              <span className="text-[10px] uppercase font-bold text-slate-300 block">Puntuación Cambridge</span>
              <div className="flex items-baseline sm:justify-end gap-1.5 mt-0.5">
                <span className="text-3xl font-black font-mono text-white">{totalMarks}</span>
                <span className="text-sm font-bold text-slate-400">/ 20</span>
              </div>
              <div className="mt-1">
                {isB2Passing ? (
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-400">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Nivel B2 Aprobado (≥ 12/20)</span>
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-amber-400">
                    <span>Revisión recomendada (&lt; 12/20)</span>
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Criteria Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-3 border-t border-slate-800">
            <div className="bg-white/5 p-3 rounded-xl border border-white/10 text-center">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Content</span>
              <span className="text-lg font-bold font-mono text-emerald-400">{evalData.scores.content} / 5</span>
            </div>
            <div className="bg-white/5 p-3 rounded-xl border border-white/10 text-center">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Comm. Achievement</span>
              <span className="text-lg font-bold font-mono text-indigo-400">{evalData.scores.communicativeAchievement} / 5</span>
            </div>
            <div className="bg-white/5 p-3 rounded-xl border border-white/10 text-center">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Organisation</span>
              <span className="text-lg font-bold font-mono text-sky-400">{evalData.scores.organisation} / 5</span>
            </div>
            <div className="bg-white/5 p-3 rounded-xl border border-white/10 text-center">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Language</span>
              <span className="text-lg font-bold font-mono text-amber-400">{evalData.scores.language} / 5</span>
            </div>
          </div>
        </div>

        {/* Annotated Student Text */}
        <div className="bg-white rounded-3xl p-5 border border-slate-200/90 shadow-2xs space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-slate-100">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
              Tu Redacción con Correcciones ({submission.wordCount} palabras)
            </h3>
            <span className="text-[11px] text-slate-500">
              {acceptedMistakes.length} correcciones validadas por el profesor
            </span>
          </div>

          <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/60 text-xs text-slate-800 leading-relaxed font-sans">
            <InteractiveTextAnnotator
              text={submission.extractedText || submission.originalText}
              mistakes={acceptedMistakes}
            />
          </div>
        </div>

        {/* Band 5 Exemplar Model */}
        {evalData.correctedText && (
          <div className="bg-white rounded-3xl p-5 border border-slate-200/90 shadow-2xs space-y-3">
            <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
              <Sparkles className="w-4 h-4 text-[#0d3471]" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                Modelo de Redacción Ejemplar (Banda 5)
              </h3>
            </div>
            <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/60 text-xs text-slate-900 leading-relaxed whitespace-pre-line font-sans">
              {evalData.correctedText}
            </div>
          </div>
        )}

        {/* Pedagogical Feedback & Next Steps */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-5 rounded-3xl bg-white border border-slate-200/90 shadow-2xs space-y-2">
            <div className="flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-[#0d3471]" />
              <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                Comentarios Pedagógicos del Docente
              </h4>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-line">
              {evalData.generalFeedback}
            </p>
          </div>

          <div className="p-5 rounded-3xl bg-white border border-slate-200/90 shadow-2xs space-y-2">
            <div className="flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-amber-500" />
              <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                Consejos de Mejora para la Próxima Redacción
              </h4>
            </div>
            <ul className="space-y-1.5 text-xs text-slate-700">
              {evalData.recommendations.map((rec, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="text-[#c81414] font-bold">•</span>
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </Modal>
  );
};

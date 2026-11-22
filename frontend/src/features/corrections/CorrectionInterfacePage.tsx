import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { useData } from '../../contexts/DataContext';
import { Mistake, EvaluationScores } from '../../types';
import { StatusBadge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { MistakeCard } from './MistakeCard';
import { MistakeModal } from './MistakeModal';
import { RubricScoreSliders } from './RubricScoreSliders';
import { InteractiveTextAnnotator } from './InteractiveTextAnnotator';
import { StudentPreviewModal } from './StudentPreviewModal';
import { mockCorrectionService } from '../../services/mockCorrectionService';
import { mockSubmissionService } from '../../services/mockSubmissionService';
import { useToast } from '../../contexts/ToastContext';
import { AIProcessingOverlay } from '../../components/ui/LoadingSpinner';
import { Modal } from '../../components/ui/Modal';
import { 
  ArrowLeft, 
  Sparkles, 
  Check, 
  Send, 
  Save, 
  Plus, 
  FileText, 
  Clock, 
  Lightbulb, 
  MessageSquare,
  Image as ImageIcon,
  X,
  BookOpen,
  AlertTriangle,
  Eye,
  ChevronRight,
  ChevronLeft,
  Columns,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  History,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Edit3
} from 'lucide-react';

export const CorrectionInterfacePage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { role } = useAuth();
  const { submissions, assignments, reloadAll } = useData();
  const { showToast } = useToast();

  const submission = submissions.find(s => s.id === id);
  const assignment = assignments.find(a => a.id === submission?.assignmentId);

  // View & Navigation states
  const [viewMode, setViewMode] = useState<'standard' | 'split'>('standard');
  const [selectedMistakeId, setSelectedMistakeId] = useState<string | null>(null);
  const [isStudentPreviewOpen, setIsStudentPreviewOpen] = useState(false);
  const [isPromptExpanded, setIsPromptExpanded] = useState(true);
  const [isProcessingAI, setIsProcessingAI] = useState(false);
  const [isMistakeModalOpen, setIsMistakeModalOpen] = useState(false);
  const [mistakeToEdit, setMistakeToEdit] = useState<Mistake | null>(null);

  // Handwritten Image Zoom state
  const [imageZoom, setImageZoom] = useState(100);

  // OCR correction modal state
  const [isOcrEditModalOpen, setIsOcrEditModalOpen] = useState(false);
  const [ocrEditText, setOcrEditText] = useState('');

  // Active tab for secondary content
  const [activeAnalysisTab, setActiveAnalysisTab] = useState<'analysis' | 'exemplar' | 'audit'>('analysis');

  // Editable states for teacher
  const [correctedText, setCorrectedText] = useState('');
  const [generalFeedback, setGeneralFeedback] = useState('');
  const [recommendations, setRecommendations] = useState<string[]>([]);
  const [newRecommendationInput, setNewRecommendationInput] = useState('');
  const [teacherNotes, setTeacherNotes] = useState('');
  const [scores, setScores] = useState<EvaluationScores>({
    content: 4,
    communicativeAchievement: 4,
    organisation: 4,
    language: 4,
    totalMarks: 16,
    overallGrade: 8.0,
  });

  useEffect(() => {
    if (submission?.evaluation) {
      setCorrectedText(submission.evaluation.correctedText);
      setGeneralFeedback(submission.evaluation.generalFeedback);
      setRecommendations(submission.evaluation.recommendations || []);
      setTeacherNotes(submission.evaluation.teacherNotes || '');
      setScores(submission.evaluation.scores);
      setOcrEditText(submission.extractedText || submission.originalText);
    }
  }, [submission]);

  // Serial correction navigation list (all submissions of same assignment or course)
  const groupSubmissions = submissions.filter(s => 
    assignment ? s.assignmentId === assignment.id : s.courseId === submission?.courseId
  );
  const currentSubIndex = groupSubmissions.findIndex(s => s.id === id);
  const prevSubmission = currentSubIndex > 0 ? groupSubmissions[currentSubIndex - 1] : null;
  const nextSubmission = currentSubIndex < groupSubmissions.length - 1 ? groupSubmissions[currentSubIndex + 1] : null;

  if (!submission) {
    return (
      <div className="text-center py-12">
        <p className="text-sm text-slate-500">Submission not found.</p>
        <Button variant="outline" size="sm" onClick={() => navigate(-1)} className="mt-3">
          Volver
        </Button>
      </div>
    );
  }

  const isStudent = role === 'student';
  const isTeacherOrAdmin = role === 'teacher' || role === 'admin';
  const isPublished = submission.status === 'PUBLISHED';
  const isApproved = submission.status === 'APPROVED';
  const isSubmittedOnly = submission.status === 'SUBMITTED';

  // Rule: Students must NEVER see unapproved AI corrections
  if (isStudent && !isPublished) {
    return (
      <div className="max-w-2xl mx-auto py-12 text-center space-y-4">
        <div className="w-16 h-16 rounded-3xl bg-amber-50 border border-amber-200 text-amber-700 mx-auto flex items-center justify-center">
          <Clock className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-bold text-slate-900">
          Redacción en Proceso de Corrección
        </h2>
        <p className="text-sm text-slate-600 max-w-md mx-auto leading-relaxed">
          Tu entrega para <strong>"{submission.assignmentTitle}"</strong> ha sido recibida. El docente está revisando la propuesta de la IA y asignando las bandas Cambridge definitivas.
        </p>
        <div className="pt-4">
          <Button variant="outline" size="sm" onClick={() => navigate('/dashboard')}>
            Volver al Panel
          </Button>
        </div>
      </div>
    );
  }

  // Length warning logic
  const minWords = assignment?.minWords || 140;
  const maxWords = assignment?.maxWords || 190;
  const wordCount = submission.wordCount;
  const isSeverelyShort = wordCount < minWords * 0.7;
  const isUnderMin = wordCount < minWords;
  const isOverMax = wordCount > maxWords * 1.25;

  // Trigger simulated AI processing on demand
  const handleRunAIProcessing = async () => {
    setIsProcessingAI(true);
    await mockSubmissionService.processWithAI(submission.id);
    reloadAll();
    setIsProcessingAI(false);
    showToast('success', 'Evaluación IA Generada', 'Se ha calculado la propuesta analítica inicial de bandas Cambridge.');
  };

  // Teacher saves in-progress edits
  const handleSaveTeacherDraft = () => {
    if (!submission.evaluation) return;
    mockCorrectionService.updateEvaluation(submission.id, {
      correctedText,
      generalFeedback,
      recommendations,
      teacherNotes,
      scores,
    });
    reloadAll();
    showToast('success', 'Borrador Guardado', 'Puntuaciones y comentarios del profesor actualizados.');
  };

  // Teacher Approves correction
  const handleApproveCorrection = () => {
    handleSaveTeacherDraft();
    mockCorrectionService.approveCorrection(submission.id, teacherNotes);
    reloadAll();
    showToast('success', 'Corrección Validada', 'Rúbrica aprobada. Ya está lista para ser publicada al alumno.');
  };

  // Teacher Approves and advances to Next Submission in series
  const handleApproveAndNext = () => {
    handleApproveCorrection();
    if (nextSubmission) {
      navigate(`/corrections/${nextSubmission.id}`);
      showToast('info', 'Siguiente Redacción', `Cargando redacción de ${nextSubmission.studentName}.`);
    }
  };

  // Teacher Publishes correction
  const handlePublishCorrection = () => {
    handleSaveTeacherDraft();
    mockCorrectionService.publishCorrection(submission.id);
    reloadAll();
    showToast('success', 'Corrección Publicada', 'El alumno ya puede acceder a sus notas y feedback oficiales de Cambridge.');
  };

  // Teacher Rejects / Requests Revision
  const handleRejectCorrection = () => {
    const reason = prompt('Indica las correcciones que debe realizar el alumno:') || 'Por favor revisa la longitud mínima y el desarrollo de todos los puntos del enunciado.';
    mockCorrectionService.rejectCorrection(submission.id, reason);
    reloadAll();
    showToast('warning', 'Revisión Solicitada', 'Redacción marcada como "Needs Revision".');
  };

  // One-click Accept Mistake
  const handleAcceptMistake = (mistakeId: string) => {
    mockCorrectionService.acceptMistake(submission.id, mistakeId);
    reloadAll();
    showToast('success', 'Sugerencia Aceptada', 'La corrección lingüística ha sido validada.');
  };

  // One-click Reject Mistake (False positive)
  const handleRejectMistake = (mistakeId: string) => {
    const reason = prompt('Motivo del descarte (opcional):', 'Falso positivo de la IA / Criterio docente') || 'Falso positivo de la IA';
    mockCorrectionService.rejectMistake(submission.id, mistakeId, reason);
    reloadAll();
    showToast('info', 'Sugerencia Descartada', 'Marcado como falso positivo; el texto original del alumno se mantiene.');
  };

  // Save OCR text correction
  const handleSaveOcrEdit = () => {
    mockCorrectionService.updateExtractedText(submission.id, ocrEditText);
    reloadAll();
    setIsOcrEditModalOpen(false);
    showToast('success', 'Transcripción OCR Corregida', 'Texto manuscrito actualizado sin penalizar al alumno por errores de reconocimiento.');
  };

  // Mistake management modal
  const handleSaveMistake = (data: Omit<Mistake, 'id'>, editId?: string) => {
    if (editId) {
      mockCorrectionService.updateMistake(submission.id, editId, data);
      showToast('info', 'Observación Actualizada', 'Nota de corrección guardada.');
    } else {
      mockCorrectionService.addMistake(submission.id, data);
      showToast('success', 'Observación Añadida', 'Nueva nota registrada por el docente.');
    }
    reloadAll();
  };

  const handleDeleteMistake = (mistakeId: string) => {
    mockCorrectionService.deleteMistake(submission.id, mistakeId);
    showToast('info', 'Observación Eliminada', 'Elemento retirado.');
    reloadAll();
  };

  // Recommendation management
  const handleAddRecommendation = () => {
    if (newRecommendationInput.trim()) {
      const updated = [...recommendations, newRecommendationInput.trim()];
      setRecommendations(updated);
      setNewRecommendationInput('');
    }
  };

  const handleRemoveRecommendation = (index: number) => {
    const updated = recommendations.filter((_, idx) => idx !== index);
    setRecommendations(updated);
  };

  // Scroll to mistake card when highlight in text is clicked
  const handleSelectMistakeFromText = (mistake: Mistake) => {
    setSelectedMistakeId(mistake.id);
    const cardEl = document.getElementById(`mistake-card-${mistake.id}`);
    if (cardEl) {
      cardEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  // Scroll to highlighted text when card is clicked
  const handleSelectMistakeFromCard = (mistake: Mistake) => {
    setSelectedMistakeId(mistake.id);
    const textEl = document.getElementById(`text-highlight-${mistake.id}`);
    if (textEl) {
      textEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const evaluation = submission.evaluation;
  const totalCambridgeMarks = (scores.content ?? 0) +
                             (scores.communicativeAchievement ?? 0) +
                             (scores.organisation ?? 0) +
                             (scores.language ?? 0);

  // Calculate AI precision stats for change log
  const totalMistakesCount = evaluation?.mistakes?.length || 0;
  const acceptedMistakesCount = evaluation?.mistakes?.filter(m => m.status === 'accepted').length || 0;
  const rejectedMistakesCount = evaluation?.mistakes?.filter(m => m.status === 'rejected').length || 0;
  const precisionRate = totalMistakesCount > 0 
    ? Math.round((acceptedMistakesCount / (acceptedMistakesCount + rejectedMistakesCount || 1)) * 100) 
    : 100;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-28">
      {/* Top Header: Breadcrumbs & Serial Correction Navigation */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3.5 rounded-2xl border border-slate-200/80 shadow-2xs">
        <button
          onClick={() => navigate('/submissions')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-[#0d3471] transition-colors cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Volver a la bandeja de redacciones</span>
        </button>

        {/* Serial Correction Bar */}
        {isTeacherOrAdmin && groupSubmissions.length > 1 && (
          <div className="flex items-center gap-2 bg-slate-50 px-3 py-1.5 rounded-xl border border-slate-200">
            <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">
              Corrección en Serie:
            </span>
            <span className="text-xs font-extrabold text-[#0d3471]">
              {currentSubIndex + 1} de {groupSubmissions.length}
            </span>
            <div className="flex items-center gap-1 ml-1 border-l border-slate-200 pl-2">
              <button
                type="button"
                disabled={!prevSubmission}
                onClick={() => prevSubmission && navigate(`/corrections/${prevSubmission.id}`)}
                className={`p-1 rounded-lg transition-colors cursor-pointer ${
                  prevSubmission ? 'hover:bg-slate-200 text-slate-700' : 'text-slate-300 cursor-not-allowed'
                }`}
                title="Redacción anterior del grupo"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                type="button"
                disabled={!nextSubmission}
                onClick={() => nextSubmission && navigate(`/corrections/${nextSubmission.id}`)}
                className={`p-1 rounded-lg transition-colors cursor-pointer ${
                  nextSubmission ? 'hover:bg-slate-200 text-slate-700' : 'text-slate-300 cursor-not-allowed'
                }`}
                title="Siguiente redacción del grupo"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        <div className="flex items-center gap-2">
          <StatusBadge status={submission.status} size="md" />
          {submission.submissionType === 'handwritten' && (
            <span className="text-xs font-semibold text-slate-700 bg-amber-50 border border-amber-200 px-2.5 py-1 rounded-full flex items-center gap-1">
              <ImageIcon className="w-3.5 h-3.5 text-amber-600" />
              <span>Manuscrito Digitalizado</span>
            </span>
          )}
        </div>
      </div>

      {/* Task Prompt / Enunciado Card (Indispensable para valorar Content) */}
      {assignment && (
        <div className="bg-white rounded-3xl p-5 border border-slate-200/90 shadow-2xs space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-[#0d3471]" />
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                Enunciado de la Tarea & Requisitos de Content ({assignment.writingType} • Nivel {assignment.cefrLevel})
              </h2>
            </div>
            <button
              type="button"
              onClick={() => setIsPromptExpanded(!isPromptExpanded)}
              className="text-xs font-semibold text-[#0d3471] hover:underline cursor-pointer"
            >
              {isPromptExpanded ? 'Ocultar enunciado' : 'Ver enunciado completo'}
            </button>
          </div>

          {isPromptExpanded && (
            <div className="grid grid-cols-1 md:grid-cols-12 gap-4 text-xs">
              <div className="md:col-span-8 p-3.5 bg-slate-50 rounded-2xl border border-slate-200/70 text-slate-800 leading-relaxed font-sans whitespace-pre-line">
                <p className="font-bold text-slate-900 mb-1">{assignment.title}</p>
                {assignment.instructions}
              </div>

              <div className="md:col-span-4 space-y-2">
                <div className="p-3 bg-blue-50/60 rounded-2xl border border-blue-100 space-y-1">
                  <span className="font-bold text-[#0d3471] block">Puntos Clave a Valorar (Content):</span>
                  <ul className="space-y-1 text-slate-700 text-[11px]">
                    <li className="flex items-start gap-1.5">
                      <span className="text-[#0d3471] font-bold">1.</span>
                      <span>Respuestas a los puntos y notas del enunciado.</span>
                    </li>
                    <li className="flex items-start gap-1.5">
                      <span className="text-[#0d3471] font-bold">2.</span>
                      <span>Lector meta plenamente informado (Target Reader).</span>
                    </li>
                    <li className="flex items-start gap-1.5">
                      <span className="text-[#0d3471] font-bold">3.</span>
                      <span>Longitud requerida: <strong>{minWords} - {maxWords} palabras</strong>.</span>
                    </li>
                  </ul>
                </div>

                {/* Content Checklist if available */}
                {evaluation?.contentChecklist && evaluation.contentChecklist.length > 0 && (
                  <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200 text-[11px] space-y-1">
                    <span className="font-bold text-slate-700 block">Checklist de Puntos:</span>
                    {evaluation.contentChecklist.map(pt => (
                      <div key={pt.id} className="flex items-center gap-1.5 text-slate-600">
                        {pt.covered ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                        ) : (
                          <XCircle className="w-3.5 h-3.5 text-rose-500 flex-shrink-0" />
                        )}
                        <span className={pt.covered ? 'text-slate-800' : 'text-rose-700 line-through'}>
                          {pt.label}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Automated Word Count Warning Banner */}
      {isSeverelyShort && (
        <div className="p-4 rounded-2xl bg-rose-50 border-2 border-rose-300 text-rose-900 flex items-start gap-3 shadow-xs">
          <AlertTriangle className="w-5 h-5 text-[#c81414] flex-shrink-0 mt-0.5" />
          <div className="space-y-0.5 text-xs">
            <h4 className="font-extrabold text-[#c81414]">
              Aviso Automático de Longitud: Muy por debajo del mínimo obligatorio
            </h4>
            <p className="leading-relaxed">
              El alumno ha redactado <strong>{wordCount} palabras</strong> (el mínimo reglamentario es de <strong>{minWords} palabras</strong>).
              En los exámenes de Cambridge, un defecto grave de longitud impide desarrollar los puntos del enunciado y penaliza severamente el criterio de <strong>Content</strong> (generalmente acotado a Banda 1 o 2).
            </p>
          </div>
        </div>
      )}
      {!isSeverelyShort && isUnderMin && (
        <div className="p-3.5 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 flex items-start gap-2.5 text-xs">
          <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
          <div>
            <strong>Aviso de Longitud:</strong> El texto cuenta con {wordCount} palabras, por debajo del mínimo recomendado ({minWords} palabras). Comprueba si todos los puntos de la tarea han sido cubiertos con suficiente justificación.
          </div>
        </div>
      )}
      {isOverMax && (
        <div className="p-3.5 rounded-2xl bg-blue-50 border border-blue-200 text-blue-900 flex items-start gap-2.5 text-xs">
          <HelpCircle className="w-4 h-4 text-[#0d3471] flex-shrink-0 mt-0.5" />
          <div>
            <strong>Nota de Longitud:</strong> El texto ({wordCount} palabras) supera el límite sugerido ({maxWords} palabras). En Cambridge no se descuentan puntos automáticamente por exceso de palabras, salvo que afecte negativamente a la concisión o a la organización.
          </div>
        </div>
      )}

      {/* Header Info & Submission Details */}
      <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <img
              src={submission.studentAvatar}
              alt={submission.studentName}
              className="w-12 h-12 rounded-2xl object-cover ring-2 ring-slate-100"
            />
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold text-slate-900">{submission.studentName}</h1>
                <span className="text-xs text-slate-400">({submission.studentEmail})</span>
              </div>
              <p className="text-xs font-bold text-[#0d3471] mt-0.5">
                {submission.assignmentTitle} • <span className="text-slate-500 font-normal">{submission.courseName}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
            <div className="bg-slate-50 border border-slate-100 px-3 py-1.5 rounded-xl">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Longitud</span>
              <span className="font-bold text-slate-800">{submission.wordCount} palabras</span>
            </div>
            <div className="bg-slate-50 border border-slate-100 px-3 py-1.5 rounded-xl">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Fecha</span>
              <span className="font-bold text-slate-800">{new Date(submission.submittedAt).toLocaleDateString()}</span>
            </div>

            {/* Official Cambridge Score Header Badge */}
            <div className="bg-[#0d3471] text-white px-4 py-1.5 rounded-xl shadow-xs">
              <span className="text-[10px] uppercase font-bold text-amber-300 block">Cambridge Total</span>
              <span className="text-base font-extrabold font-mono">
                {totalCambridgeMarks} / 20
              </span>
            </div>

            {/* Student Preview button */}
            {isTeacherOrAdmin && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsStudentPreviewOpen(true)}
                icon={<Eye className="w-3.5 h-3.5 text-[#0d3471]" />}
                className="text-xs py-1.5"
              >
                Vista Alumno
              </Button>
            )}
          </div>
        </div>

        {/* View Mode Toggle (Standard vs Side-by-Side Split View for Handwritten) */}
        {submission.submissionType === 'handwritten' && submission.imageUrl && (
          <div className="mt-5 pt-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button
                onClick={() => setViewMode('standard')}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                  viewMode === 'standard'
                    ? 'bg-[#0d3471] text-white shadow-2xs'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                Vista Estándar
              </button>
              <button
                onClick={() => setViewMode('split')}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 ${
                  viewMode === 'split'
                    ? 'bg-[#0d3471] text-white shadow-2xs'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                <Columns className="w-3.5 h-3.5" />
                <span>Foto y Transcripción Lado a Lado (Split View)</span>
              </button>
            </div>

            {isTeacherOrAdmin && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setOcrEditText(submission.extractedText || submission.originalText);
                  setIsOcrEditModalOpen(true);
                }}
                icon={<Edit3 className="w-3.5 h-3.5 text-amber-600" />}
                className="text-xs py-1 text-slate-700 bg-amber-50/50 hover:bg-amber-100/50 border-amber-200"
              >
                Corregir Lectura OCR Manuscrita
              </Button>
            )}
          </div>
        )}
      </div>

      {/* Side-by-Side (Split View) Mode for Handwritten Submissions */}
      {viewMode === 'split' && submission.imageUrl && (
        <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Columns className="w-4 h-4 text-[#0d3471]" />
              <h3 className="text-sm font-bold text-slate-900">
                Verificación Visual: Cuaderno Original Manuscrito vs Transcripción
              </h3>
            </div>
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg">
                <button
                  type="button"
                  onClick={() => setImageZoom(Math.max(60, imageZoom - 20))}
                  className="p-1 hover:bg-white rounded transition-colors text-slate-600 cursor-pointer"
                  title="Alejar imagen"
                >
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <span className="text-[10px] font-mono font-bold px-1 text-slate-700">{imageZoom}%</span>
                <button
                  type="button"
                  onClick={() => setImageZoom(Math.min(200, imageZoom + 20))}
                  className="p-1 hover:bg-white rounded transition-colors text-slate-600 cursor-pointer"
                  title="Acercar imagen"
                >
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setImageZoom(100)}
                  className="p-1 hover:bg-white rounded transition-colors text-slate-600 cursor-pointer"
                  title="Restablecer zoom"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                </button>
              </div>
              <button
                onClick={() => setViewMode('standard')}
                className="text-xs text-[#0d3471] font-semibold hover:underline cursor-pointer ml-2"
              >
                Cerrar Split
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Left: Original Photo with zoom */}
            <div className="rounded-2xl border border-slate-200 bg-slate-900/5 p-3 flex flex-col items-center justify-center min-h-[500px] max-h-[650px] overflow-auto">
              <img
                src={submission.imageUrl}
                alt="Manuscrito original del alumno"
                style={{ transform: `scale(${imageZoom / 100})`, transformOrigin: 'top center' }}
                className="max-w-full rounded-xl shadow-md border border-slate-300 transition-transform duration-200"
              />
            </div>

            {/* Right: Editable Transcription Canvas */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 flex flex-col justify-between max-h-[650px] overflow-y-auto">
              <div>
                <div className="flex items-center justify-between pb-2 mb-3 border-b border-slate-200">
                  <span className="text-xs font-bold text-slate-800">
                    Transcripción Reconocida ({submission.wordCount} palabras)
                  </span>
                  <span className="text-[10px] text-slate-400">
                    Haz clic en cualquier palabra resaltada para ver la sugerencia
                  </span>
                </div>
                <div className="p-3 bg-white rounded-xl border border-slate-200/80 text-xs text-slate-800 leading-relaxed font-sans">
                  <InteractiveTextAnnotator
                    text={submission.extractedText || submission.originalText}
                    mistakes={evaluation?.mistakes || []}
                    selectedMistakeId={selectedMistakeId}
                    onSelectMistake={handleSelectMistakeFromText}
                  />
                </div>
              </div>

              {isTeacherOrAdmin && (
                <div className="mt-4 pt-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
                  <span>¿Alguna palabra fue mal leída por el OCR?</span>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setOcrEditText(submission.extractedText || submission.originalText);
                      setIsOcrEditModalOpen(true);
                    }}
                    className="text-xs"
                  >
                    Editar Transcripción
                  </Button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Main Grid: Correction Canvas & Rubric Scoring */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">

        {/* Left Column (7 cols): Interactive Text & Pedagogical Views */}
        <div className="lg:col-span-7 space-y-6">

          {/* Student's Text Card with Bidirectional Interactive Annotator */}
          <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-3">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#0d3471]" />
                <h3 className="text-sm font-bold text-slate-900">
                  {submission.submissionType === 'handwritten' ? 'Texto Transcrito del Alumno (Interactivo)' : 'Redacción del Alumno (Interactiva)'}
                </h3>
              </div>
              <div className="flex items-center gap-3 text-xs">
                <span className="text-[11px] font-mono text-slate-400">
                  {submission.wordCount} palabras
                </span>
                {submission.submissionType === 'handwritten' && isTeacherOrAdmin && (
                  <button
                    onClick={() => {
                      setOcrEditText(submission.extractedText || submission.originalText);
                      setIsOcrEditModalOpen(true);
                    }}
                    className="text-[#0d3471] hover:underline text-[11px] font-semibold cursor-pointer"
                  >
                    Editar OCR
                  </button>
                )}
              </div>
            </div>

            {/* Instruction badge for teacher */}
            <div className="p-2.5 rounded-xl bg-blue-50/70 text-[11px] text-[#0d3471] flex items-center justify-between">
              <span>
                💡 <strong>Interactividad bidireccional:</strong> Haz clic en cualquier error resaltado para localizar su tarjeta de corrección y aceptarlo/descartarlo con 1 clic.
              </span>
              <span className="text-[10px] font-bold text-slate-500 hidden sm:inline">
                {evaluation?.mistakes?.length || 0} observaciones
              </span>
            </div>

            {/* Interactive text canvas */}
            <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/70 text-xs text-slate-800 leading-relaxed font-sans">
              <InteractiveTextAnnotator
                text={submission.extractedText || submission.originalText}
                mistakes={evaluation?.mistakes || []}
                selectedMistakeId={selectedMistakeId}
                onSelectMistake={handleSelectMistakeFromText}
              />
            </div>
          </div>

          {/* Secondary Views Navigation (Exemplar Band 5 / Feedback / Change Log) */}
          <div className="flex items-center gap-2 border-b border-slate-200 pb-2">
            <button
              type="button"
              onClick={() => setActiveAnalysisTab('analysis')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                activeAnalysisTab === 'analysis'
                  ? 'bg-[#0d3471] text-white shadow-2xs'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              Feedback Pedagógico
            </button>
            <button
              type="button"
              onClick={() => setActiveAnalysisTab('exemplar')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 ${
                activeAnalysisTab === 'exemplar'
                  ? 'bg-[#0d3471] text-white shadow-2xs'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Versión Ejemplar (Banda 5)</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveAnalysisTab('audit')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 ${
                activeAnalysisTab === 'audit'
                  ? 'bg-[#0d3471] text-white shadow-2xs'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              <History className="w-3.5 h-3.5" />
              <span>Registro de Cambios & Precisión IA ({precisionRate}%)</span>
            </button>
          </div>

          {/* Tab 1: Pedagogical Feedback & Recommendations */}
          {activeAnalysisTab === 'analysis' && (
            <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <MessageSquare className="w-4 h-4 text-[#0d3471]" />
                  <h3 className="text-sm font-bold text-slate-900">
                    Comentarios Pedagógicos Generales
                  </h3>
                </div>
              </div>

              {isTeacherOrAdmin ? (
                <textarea
                  rows={4}
                  value={generalFeedback}
                  onChange={e => setGeneralFeedback(e.target.value)}
                  className="w-full p-3.5 text-xs rounded-2xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 text-slate-800 leading-relaxed font-sans"
                  placeholder="Proporciona feedback cualitativo sobre el cumplimiento de la tarea y el impacto en el lector..."
                />
              ) : (
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs text-slate-800 leading-relaxed whitespace-pre-line font-sans">
                  {generalFeedback}
                </div>
              )}

              {/* Recommendations */}
              <div>
                <h4 className="text-xs font-bold text-slate-800 flex items-center gap-1.5 mb-2">
                  <Lightbulb className="w-3.5 h-3.5 text-amber-500" />
                  <span>Recomendaciones para próximas redacciones:</span>
                </h4>

                <ul className="space-y-1.5">
                  {recommendations.map((rec, idx) => (
                    <li
                      key={idx}
                      className="p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 text-xs text-slate-800 flex items-start justify-between gap-2"
                    >
                      <div className="flex items-start gap-2">
                        <span className="font-bold text-[#c81414] mt-0.5">•</span>
                        <span>{rec}</span>
                      </div>
                      {isTeacherOrAdmin && (
                        <button
                          type="button"
                          onClick={() => handleRemoveRecommendation(idx)}
                          className="text-slate-400 hover:text-[#c81414] p-0.5 cursor-pointer"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </li>
                  ))}
                </ul>

                {isTeacherOrAdmin && (
                  <div className="mt-3 flex items-center gap-2">
                    <input
                      type="text"
                      value={newRecommendationInput}
                      onChange={e => setNewRecommendationInput(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          handleAddRecommendation();
                        }
                      }}
                      placeholder="Añadir recomendación práctica..."
                      className="flex-1 px-3 py-1.5 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:bg-white text-slate-800"
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleAddRecommendation}
                      className="text-xs py-1.5"
                    >
                      Añadir
                    </Button>
                  </div>
                )}
              </div>

              {/* Teacher Private Notes */}
              {isTeacherOrAdmin && (
                <div className="pt-3 border-t border-slate-100">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
                    Notas Internas Docentes (Privadas - Ocultas al alumno):
                  </span>
                  <input
                    type="text"
                    value={teacherNotes}
                    onChange={e => setTeacherNotes(e.target.value)}
                    placeholder="e.g. Justificación de nota o moderación del departamento..."
                    className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:bg-white text-slate-700 italic"
                  />
                </div>
              )}
            </div>
          )}

          {/* Tab 2: Exemplar Band 5 Model */}
          {activeAnalysisTab === 'exemplar' && (
            <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-3">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#0d3471]" />
                  <h3 className="text-sm font-bold text-slate-900">
                    Versión Ejemplar Cambridge (Banda 5)
                  </h3>
                </div>
                {isTeacherOrAdmin && (
                  <span className="text-[10px] text-[#0d3471] font-bold bg-[#0d3471]/10 px-2 py-0.5 rounded border border-[#0d3471]/20">
                    Editable por el docente
                  </span>
                )}
              </div>

              {isTeacherOrAdmin ? (
                <textarea
                  rows={8}
                  value={correctedText}
                  onChange={e => setCorrectedText(e.target.value)}
                  className="w-full p-4 text-xs font-sans rounded-2xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50/50 text-slate-900 leading-relaxed font-medium"
                  placeholder="Versión refinada demostrando descriptores de Banda 5..."
                />
              ) : (
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 text-xs text-slate-900 whitespace-pre-line leading-relaxed font-sans">
                  {correctedText}
                </div>
              )}

              <p className="text-[11px] text-slate-400 italic">
                Nota: Esta versión ejemplar ilustra al estudiante cómo resolver la tarea alcanzando los descriptores de Banda 5 en vocabulario formal, organización y registro.
              </p>
            </div>
          )}

          {/* Tab 3: Change Log & AI Accuracy Audit */}
          {activeAnalysisTab === 'audit' && (
            <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <History className="w-4 h-4 text-[#0d3471]" />
                  <h3 className="text-sm font-bold text-slate-900">
                    Registro de Modificaciones & Auditoría de Precisión IA
                  </h3>
                </div>
                <span className="text-xs font-bold text-[#0d3471] bg-[#0d3471]/10 px-2.5 py-1 rounded-full">
                  Precisión IA: {precisionRate}% de acierto
                </span>
              </div>

              {/* Stats overview */}
              <div className="grid grid-cols-3 gap-3">
                <div className="p-3 rounded-2xl bg-emerald-50 border border-emerald-100 text-center">
                  <span className="text-[10px] font-bold uppercase text-emerald-800 block">Sugerencias Validadas</span>
                  <span className="text-xl font-bold font-mono text-emerald-700">{acceptedMistakesCount}</span>
                </div>
                <div className="p-3 rounded-2xl bg-rose-50 border border-rose-100 text-center">
                  <span className="text-[10px] font-bold uppercase text-rose-800 block">Falsos Positivos Descartados</span>
                  <span className="text-xl font-bold font-mono text-[#c81414]">{rejectedMistakesCount}</span>
                </div>
                <div className="p-3 rounded-2xl bg-slate-50 border border-slate-200 text-center">
                  <span className="text-[10px] font-bold uppercase text-slate-600 block">Banda Cambridge</span>
                  <span className="text-xl font-bold font-mono text-[#0d3471]">{totalCambridgeMarks} / 20</span>
                </div>
              </div>

              {/* Change history list */}
              <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
                {evaluation?.changeLog && evaluation.changeLog.length > 0 ? (
                  evaluation.changeLog.map(entry => (
                    <div
                      key={entry.id}
                      className="p-3 rounded-xl bg-slate-50 border border-slate-200/80 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-slate-800">{entry.author}</span>
                        <span className="text-[10px] text-slate-400">
                          {new Date(entry.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>
                      <p className="text-slate-700 leading-relaxed">{entry.description}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-400 text-center py-4">
                    Aún no se han registrado cambios manuales del profesor sobre esta entrega.
                  </p>
                )}
              </div>
            </div>
          )}

        </div>

        {/* Right Column (5 cols): Cambridge Rubric Sliders & Identified Observations */}
        <div className="lg:col-span-5 space-y-6">

          {/* Rubric Scores Card */}
          <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-4">
              <div className="flex items-center gap-1.5">
                <BookOpen className="w-4 h-4 text-[#0d3471]" />
                <h3 className="text-sm font-bold text-slate-900">
                  Rúbrica Cambridge (0 a 5 bandas)
                </h3>
              </div>
              {isTeacherOrAdmin && (
                <span className="text-[10px] text-[#0d3471] font-bold bg-[#0d3471]/10 px-2 py-0.5 rounded">
                  Notas Enteras (0 - 5)
                </span>
              )}
            </div>

            <RubricScoreSliders
              scores={scores}
              suggestedOverallGrade={evaluation?.suggestedOverallGrade || 8.0}
              isEditable={isTeacherOrAdmin}
              onChangeScores={newScores => setScores(newScores)}
              cefrLevel={assignment?.cefrLevel}
              examType={assignment?.rubric?.examType === 'CAE' ? 'CAE' : 'FCE'}
            />
          </div>

          {/* Identified Observations Card (One-click Accept / Reject) */}
          <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-4">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Observaciones Lingüísticas ({evaluation?.mistakes?.length || 0})
                </h3>
                <p className="text-[11px] text-slate-500">
                  Acepta o descarta cada sugerencia con un solo clic
                </p>
              </div>

              {isTeacherOrAdmin && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setMistakeToEdit(null);
                    setIsMistakeModalOpen(true);
                  }}
                  className="text-xs py-1"
                  icon={<Plus className="w-3.5 h-3.5" />}
                >
                  Nueva
                </Button>
              )}
            </div>

            <div className="space-y-3 max-h-[550px] overflow-y-auto pr-1">
              {evaluation?.mistakes?.length === 0 ? (
                <div className="text-center py-6 text-slate-400 text-xs">
                  No se han detectado deslices lingüísticos significativos.
                </div>
              ) : (
                evaluation?.mistakes?.map(mistake => (
                  <MistakeCard
                    key={mistake.id}
                    mistake={mistake}
                    isEditable={isTeacherOrAdmin}
                    isSelected={selectedMistakeId === mistake.id}
                    onSelect={handleSelectMistakeFromCard}
                    onAccept={id => handleAcceptMistake(id)}
                    onReject={id => handleRejectMistake(id)}
                    onEdit={m => {
                      setMistakeToEdit(m);
                      setIsMistakeModalOpen(true);
                    }}
                    onDelete={id => handleDeleteMistake(id)}
                  />
                ))
              )}
            </div>
          </div>

        </div>

      </div>

      {/* Floating Sticky Action Bar (Always visible while scrolling) */}
      {isTeacherOrAdmin && (
        <div className="fixed bottom-4 left-0 right-0 max-w-5xl mx-auto px-4 z-40">
          <div className="bg-slate-900/95 backdrop-blur-md text-white p-3.5 rounded-2xl shadow-2xl border border-slate-700/80 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <img
                src={submission.studentAvatar}
                alt={submission.studentName}
                className="w-8 h-8 rounded-xl object-cover ring-1 ring-white/20"
              />
              <div>
                <p className="text-xs font-bold text-white leading-none">
                  {submission.studentName}
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">
                  Puntuación Cambridge actual:{' '}
                  <strong className="text-amber-300 font-mono text-xs font-black">
                    {totalCambridgeMarks} / 20
                  </strong>{' '}
                  ({totalCambridgeMarks >= 12 ? 'B2 Pass' : 'Bajo límite'})
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleSaveTeacherDraft}
                className="bg-white/10 text-white border-white/20 hover:bg-white/20 text-xs py-1.5"
                icon={<Save className="w-3.5 h-3.5 text-slate-300" />}
              >
                Guardar
              </Button>

              <Button
                variant="secondary"
                size="sm"
                onClick={handleRejectCorrection}
                className="text-[#c81414] hover:bg-red-50 border border-red-200 text-xs bg-white py-1.5"
              >
                Pedir Revisión
              </Button>

              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsStudentPreviewOpen(true)}
                className="bg-white/10 text-white border-white/20 hover:bg-white/20 text-xs py-1.5"
                icon={<Eye className="w-3.5 h-3.5 text-amber-300" />}
              >
                Vista Alumno
              </Button>

              {!isApproved ? (
                <>
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={handleApproveCorrection}
                    className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs py-1.5"
                    icon={<Check className="w-3.5 h-3.5 text-white" />}
                  >
                    Aprobar Rúbrica
                  </Button>
                  {nextSubmission && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={handleApproveAndNext}
                      className="bg-[#0d3471] hover:bg-[#08234d] text-white font-bold text-xs py-1.5 shadow-xs"
                      icon={<ChevronRight className="w-3.5 h-3.5" />}
                    >
                      Aprobar y Siguiente ▶
                    </Button>
                  )}
                </>
              ) : (
                <Button
                  variant="accent"
                  size="sm"
                  onClick={handlePublishCorrection}
                  className="font-bold text-xs py-1.5 shadow-xs"
                  icon={<Send className="w-3.5 h-3.5" />}
                >
                  Publicar al Alumno
                </Button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* OCR Edit Modal for handwritten manuscripts */}
      <Modal
        isOpen={isOcrEditModalOpen}
        onClose={() => setIsOcrEditModalOpen(false)}
        title="Corregir Lectura OCR del Manuscrito"
        maxWidth="lg"
      >
        <div className="space-y-4">
          <p className="text-xs text-slate-600 leading-relaxed">
            Si la IA interpretó erróneamente algún trazo o letra manuscrita del cuaderno, corrígelo aquí para que no se le atribuya como un error ortográfico o gramatical al alumno:
          </p>
          <textarea
            rows={10}
            value={ocrEditText}
            onChange={e => setOcrEditText(e.target.value)}
            className="w-full p-3.5 text-xs font-sans rounded-2xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 text-slate-800 leading-relaxed"
          />
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setIsOcrEditModalOpen(false)}
            >
              Cancelar
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={handleSaveOcrEdit}
              className="bg-[#0d3471]"
            >
              Guardar Corrección de Lectura
            </Button>
          </div>
        </div>
      </Modal>

      {/* Student View Preview Modal */}
      <StudentPreviewModal
        isOpen={isStudentPreviewOpen}
        onClose={() => setIsStudentPreviewOpen(false)}
        submission={submission}
        assignment={assignment}
      />

      {/* Mistake Edit/Add Modal */}
      <MistakeModal
        isOpen={isMistakeModalOpen}
        onClose={() => setIsMistakeModalOpen(false)}
        onSave={handleSaveMistake}
        mistakeToEdit={mistakeToEdit}
      />

      {/* AI Processing Overlay */}
      <AIProcessingOverlay
        isOpen={isProcessingAI}
      />
    </div>
  );
};

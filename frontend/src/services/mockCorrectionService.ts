import { Evaluation, Mistake, EvaluationScores, Submission, AIChangeLogEntry } from '../types';
import { storageService } from './storageService';

export const mockCorrectionService = {
  getEvaluation(submissionId: string): Evaluation | undefined {
    const submission = storageService.getSubmissions().find(s => s.id === submissionId);
    return submission?.evaluation;
  },

  updateEvaluation(submissionId: string, newEvaluation: Partial<Evaluation>): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    submissions[index].evaluation = {
      ...submissions[index].evaluation!,
      ...newEvaluation,
      reviewedByTeacher: true,
      updatedAt: new Date().toISOString(),
    };

    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  updateScores(submissionId: string, scores: EvaluationScores, author = 'Docente'): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    const currentScores = submissions[index].evaluation!.scores;
    const changeLog = submissions[index].evaluation!.changeLog || [];

    // Track score adjustment
    if (currentScores.totalMarks !== scores.totalMarks) {
      changeLog.push({
        id: `chg-${Date.now()}`,
        timestamp: new Date().toISOString(),
        category: 'score',
        author,
        description: `Banda Cambridge ajustada: ${scores.totalMarks}/20 (antes ${currentScores.totalMarks}/20). Criterios: C:${scores.content} CA:${scores.communicativeAchievement} O:${scores.organisation} L:${scores.language}`,
        previousValue: `${currentScores.totalMarks}/20`,
        newValue: `${scores.totalMarks}/20`
      });
    }

    submissions[index].evaluation!.scores = { ...scores };
    submissions[index].evaluation!.suggestedOverallGrade = scores.overallGrade;
    submissions[index].evaluation!.reviewedByTeacher = true;
    submissions[index].evaluation!.changeLog = changeLog;
    submissions[index].evaluation!.updatedAt = new Date().toISOString();

    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  acceptMistake(submissionId: string, mistakeId: string, author = 'Profesor'): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    const mistakes = submissions[index].evaluation!.mistakes;
    const mIdx = mistakes.findIndex(m => m.id === mistakeId);
    if (mIdx !== -1) {
      mistakes[mIdx].status = 'accepted';
      const changeLog = submissions[index].evaluation!.changeLog || [];
      changeLog.push({
        id: `chg-${Date.now()}`,
        timestamp: new Date().toISOString(),
        category: 'mistake_accepted',
        author,
        description: `Sugerencia IA aceptada: "${mistakes[mIdx].original}" → "${mistakes[mIdx].correction}"`,
        newValue: 'Aceptada'
      });
      submissions[index].evaluation!.changeLog = changeLog;
      submissions[index].evaluation!.reviewedByTeacher = true;
      submissions[index].evaluation!.updatedAt = new Date().toISOString();
      storageService.saveSubmissions(submissions);
    }
    return submissions[index];
  },

  rejectMistake(submissionId: string, mistakeId: string, reason = 'Falso positivo IA / Criterio docente', author = 'Profesor'): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    const mistakes = submissions[index].evaluation!.mistakes;
    const mIdx = mistakes.findIndex(m => m.id === mistakeId);
    if (mIdx !== -1) {
      mistakes[mIdx].status = 'rejected';
      mistakes[mIdx].rejectionReason = reason;
      const changeLog = submissions[index].evaluation!.changeLog || [];
      changeLog.push({
        id: `chg-${Date.now()}`,
        timestamp: new Date().toISOString(),
        category: 'mistake_rejected',
        author,
        description: `Sugerencia IA descartada: "${mistakes[mIdx].original}" (${reason})`,
        previousValue: mistakes[mIdx].correction,
        newValue: 'Descartada'
      });
      submissions[index].evaluation!.changeLog = changeLog;
      submissions[index].evaluation!.reviewedByTeacher = true;
      submissions[index].evaluation!.updatedAt = new Date().toISOString();
      storageService.saveSubmissions(submissions);
    }
    return submissions[index];
  },

  updateMistake(submissionId: string, mistakeId: string, updatedMistake: Partial<Mistake>): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    const mIdx = submissions[index].evaluation!.mistakes.findIndex(m => m.id === mistakeId);
    if (mIdx !== -1) {
      submissions[index].evaluation!.mistakes[mIdx] = {
        ...submissions[index].evaluation!.mistakes[mIdx],
        ...updatedMistake,
      };
      submissions[index].evaluation!.reviewedByTeacher = true;
      submissions[index].evaluation!.updatedAt = new Date().toISOString();
      storageService.saveSubmissions(submissions);
    }

    return submissions[index];
  },

  deleteMistake(submissionId: string, mistakeId: string): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    submissions[index].evaluation!.mistakes = submissions[index].evaluation!.mistakes.filter(m => m.id !== mistakeId);
    submissions[index].evaluation!.reviewedByTeacher = true;
    submissions[index].evaluation!.updatedAt = new Date().toISOString();
    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  addMistake(submissionId: string, mistake: Omit<Mistake, 'id'>): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    const newMistake: Mistake = {
      ...mistake,
      id: `mst-${Date.now()}`,
      status: 'accepted' // Manually added by teacher is automatically accepted
    };

    submissions[index].evaluation!.mistakes.push(newMistake);
    const changeLog = submissions[index].evaluation!.changeLog || [];
    changeLog.push({
      id: `chg-${Date.now()}`,
      timestamp: new Date().toISOString(),
      category: 'mistake_added',
      author: 'Profesor',
      description: `Observación añadida manualmente por docente: "${newMistake.original}" → "${newMistake.correction}"`,
      newValue: 'Añadida'
    });
    submissions[index].evaluation!.changeLog = changeLog;
    submissions[index].evaluation!.reviewedByTeacher = true;
    submissions[index].evaluation!.updatedAt = new Date().toISOString();
    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  updateExtractedText(submissionId: string, newText: string): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1) return null;

    submissions[index].extractedText = newText;
    const words = newText.trim().split(/\s+/).filter(Boolean).length;
    submissions[index].wordCount = words;

    if (submissions[index].evaluation) {
      const changeLog = submissions[index].evaluation!.changeLog || [];
      changeLog.push({
        id: `chg-${Date.now()}`,
        timestamp: new Date().toISOString(),
        category: 'text_edit',
        author: 'Profesor',
        description: `Transcripción OCR ajustada manualmente por el docente (${words} palabras). Corrige posibles errores de lectura manuscrita.`,
        newValue: `${words} palabras`
      });
      submissions[index].evaluation!.changeLog = changeLog;
      submissions[index].evaluation!.updatedAt = new Date().toISOString();
    }

    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  approveCorrection(submissionId: string, teacherNotes?: string): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    submissions[index].status = 'APPROVED';
    submissions[index].evaluation!.reviewedByTeacher = true;
    submissions[index].evaluation!.approvedAt = new Date().toISOString();
    if (teacherNotes !== undefined) {
      submissions[index].evaluation!.teacherNotes = teacherNotes;
    }

    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  publishCorrection(submissionId: string): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1 || !submissions[index].evaluation) return null;

    submissions[index].status = 'PUBLISHED';
    submissions[index].evaluation!.publishedAt = new Date().toISOString();
    submissions[index].evaluation!.updatedAt = new Date().toISOString();

    storageService.saveSubmissions(submissions);
    return submissions[index];
  },

  rejectCorrection(submissionId: string, reason: string): Submission | null {
    const submissions = storageService.getSubmissions();
    const index = submissions.findIndex(s => s.id === submissionId);
    if (index === -1) return null;

    submissions[index].status = 'NEEDS_REVISION';
    if (submissions[index].evaluation) {
      submissions[index].evaluation!.teacherNotes = reason;
      submissions[index].evaluation!.updatedAt = new Date().toISOString();
    }

    storageService.saveSubmissions(submissions);
    return submissions[index];
  }
};

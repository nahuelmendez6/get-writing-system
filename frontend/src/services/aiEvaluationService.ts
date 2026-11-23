import { Evaluation, Mistake, EvaluationScores } from '../types';

export interface AIBackendEvaluationResponse {
  submission_id: string;
  word_count: number;
  mistakes: Array<{
    id: string;
    start_index: number;
    end_index: number;
    quote: string;
    correction: string;
    category: 'grammar' | 'spelling' | 'punctuation' | 'vocabulary' | 'style';
    code?: string;
    explanation: string;
  }>;
  praise_highlights?: string[];
  correction_mode?: string;
  exemplar_model: string;
  rubric_evaluation: {
    criteria: Array<{
      name: string;
      score: number;
      max_score: number;
      band_descriptor: string;
      justification: string;
    }>;
    raw_score: number;
    max_raw_score: number;
    institutional_score: number;
  };
  feedback: {
    overall_feedback: string;
    strengths: string[];
    areas_for_improvement: string[];
    actionable_tips: string[];
    c1_level_up_goal?: string;
    checklist_audit?: Record<string, any>;
    suggested_rewrites?: Array<{ original: string; suggestion: string }>;
  };
  ai_detection: {
    probability: number;
    is_likely_ai: boolean;
    confidence: 'LOW' | 'MEDIUM' | 'HIGH';
    rationale: string;
  };
  ocr_applied: boolean;
  extracted_text: string | null;
  zdr_enforced: boolean;
  sanitized_pii_count: number;
  token_usage: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
    estimated_cost_usd: number;
    model_name: string;
  };
  status: string;
  execution_time_seconds: number;
}

const AI_SERVICE_BASE_URL = (
  (import.meta as any).env?.VITE_AI_SERVICE_URL || 'http://localhost:8001'
).replace(/\/$/, '');

/**
 * Service to connect Frontend with Get Idiomas AI Service (LangGraph Engine).
 */
export const aiEvaluationService = {
  /**
   * Health check to test if real AI Service microservice is running.
   */
  async checkHealth(): Promise<boolean> {
    try {
      const res = await fetch(`${AI_SERVICE_BASE_URL}/health`, {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
      return res.ok;
    } catch {
      return false;
    }
  },

  /**
   * Send text or handwritten image to AI Service evaluation pipeline with specific prompt options.
   */
  async evaluateSubmission(params: {
    submissionId: string;
    studentText?: string;
    imageBase64?: string;
    taskPrompt: string;
    level: string;
    textType: string;
    correctionMode?: string;
    minWords?: number;
    maxWords?: number;
  }): Promise<{
    evaluation: Evaluation;
    extractedText: string;
    wordCount: number;
    isRealAI: boolean;
  }> {
    const isServiceAvailable = await this.checkHealth();

    if (!isServiceAvailable) {
      console.warn(
        `[aiEvaluationService] AI Service at ${AI_SERVICE_BASE_URL} is offline. Using local simulation.`
      );
      throw new Error('AI_SERVICE_UNAVAILABLE');
    }

    // Clean imageBase64 if Data URL prefix is present
    let rawImage = params.imageBase64;
    if (rawImage && rawImage.includes('base64,')) {
      rawImage = rawImage.split('base64,')[1];
    }

    const payload = {
      submission_id: params.submissionId,
      student_text: params.studentText || '',
      image_base64: rawImage || null,
      task_prompt: params.taskPrompt || 'Cambridge Writing Assessment Task',
      level: normalizeLevel(params.level),
      text_type: normalizeTextType(params.textType),
      correction_mode: params.correctionMode || undefined,
      min_words: params.minWords || (params.level.toUpperCase().includes('C1') ? 220 : 140),
      max_words: params.maxWords || (params.level.toUpperCase().includes('C1') ? 260 : 190),
    };

    const response = await fetch(`${AI_SERVICE_BASE_URL}/internal/v1/evaluate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`AI Service error (${response.status}): ${errorText}`);
    }

    const data: AIBackendEvaluationResponse = await response.json();
    return this.transformBackendResponse(params.submissionId, data, params.studentText);
  },

  /**
   * Transforms the AI microservice response into the prototype Evaluation domain model.
   */
  transformBackendResponse(
    submissionId: string,
    data: AIBackendEvaluationResponse,
    fallbackText?: string
  ): {
    evaluation: Evaluation;
    extractedText: string;
    wordCount: number;
    isRealAI: boolean;
  } {
    const finalOriginalText = data.extracted_text || fallbackText || '';
    const wordCount = data.word_count || finalOriginalText.split(/\s+/).filter(Boolean).length;

    // 1. Transform Mistakes with Departmental Codes
    const mistakes: Mistake[] = data.mistakes.map((m, idx) => ({
      id: m.id || `mst-ai-${idx + 1}`,
      original: m.quote,
      correction: m.correction,
      type: m.category as any,
      code: m.code || (m.category === 'spelling' ? '[SP]' : m.category === 'vocabulary' ? '[WW]' : m.category === 'style' ? '[INF]' : '[GR]'),
      explanation: m.explanation,
      impactLevel: m.category === 'grammar' ? 'moderate' : 'minor',
      status: 'pending',
      startIndex: m.start_index,
      endIndex: m.end_index,
    }));

    // 2. Transform Cambridge Rubric Scores
    const criteriaMap: Record<string, { score: number; desc: string; just: string }> = {};
    for (const c of data.rubric_evaluation.criteria) {
      criteriaMap[c.name.toLowerCase()] = {
        score: Math.round(c.score),
        desc: c.band_descriptor,
        just: c.justification,
      };
    }

    const contentScore = criteriaMap['content']?.score ?? 4;
    const commScore = criteriaMap['communicative achievement']?.score ?? 4;
    const orgScore = criteriaMap['organisation']?.score ?? 4;
    const langScore = criteriaMap['language']?.score ?? 4;
    const totalMarks = data.rubric_evaluation.raw_score || (contentScore + commScore + orgScore + langScore);
    const overallGrade = +(data.rubric_evaluation.institutional_score || (totalMarks / 2)).toFixed(1);

    const scores: EvaluationScores = {
      content: contentScore,
      communicativeAchievement: commScore,
      organisation: orgScore,
      language: langScore,
      totalMarks,
      overallGrade,
      bandRationales: {
        content: criteriaMap['content']?.just,
        communicativeAchievement: criteriaMap['communicative achievement']?.just,
        organisation: criteriaMap['organisation']?.just,
        language: criteriaMap['language']?.just,
      },
      grammar: +(langScore * 2).toFixed(1),
      vocabulary: +(langScore * 2).toFixed(1),
      coherenceCohesion: +(orgScore * 2).toFixed(1),
      taskAchievement: +(contentScore * 2).toFixed(1),
    };

    // 3. Assemble Evaluation entity
    const evaluation: Evaluation = {
      id: `eval-${Date.now()}`,
      submissionId,
      originalText: finalOriginalText,
      correctedText: data.exemplar_model || finalOriginalText,
      mistakes,
      scores,
      aiProposedScores: { ...scores },
      suggestedOverallGrade: overallGrade,
      generalFeedback: data.feedback.overall_feedback,
      recommendations: [
        ...data.feedback.actionable_tips,
        ...data.feedback.areas_for_improvement,
      ],
      checklistAudit: data.feedback.checklist_audit || {},
      suggestedRewrites: data.feedback.suggested_rewrites || [],
      praiseHighlights: data.praise_highlights || [],
      c1LevelUpGoal: data.feedback.c1_level_up_goal,
      correctionMode: data.correction_mode,
      aiConfidence: data.ai_detection?.is_likely_ai ? 85 : 95,
      reviewedByTeacher: false,
      teacherNotes: `Evaluación generada con plantilla calibrada por ${data.token_usage?.model_name || 'IA Engine'}. Tokens: ${data.token_usage?.total_tokens || 0}. ZDR verificado: ${data.zdr_enforced ? 'Sí' : 'No'}.`,
      changeLog: [
        {
          id: `chg-${Date.now()}-ai`,
          timestamp: new Date().toISOString(),
          category: 'score',
          author: `AI Engine (${data.token_usage?.model_name || 'LangGraph'})`,
          description: `Evaluación calibrada completada en ${data.execution_time_seconds}s. Total Cambridge: ${totalMarks}/20. Calificación: ${overallGrade}/10.`,
          newValue: `${totalMarks}/20`,
        },
      ],
      updatedAt: new Date().toISOString(),
    };

    return {
      evaluation,
      extractedText: finalOriginalText,
      wordCount,
      isRealAI: true,
    };
  },
};

function normalizeLevel(level: string): 'B1' | 'B2' | 'C1' | 'C2' {
  const upper = (level || 'B2').toUpperCase();
  if (upper.includes('B1')) return 'B1';
  if (upper.includes('C1')) return 'C1';
  if (upper.includes('C2')) return 'C2';
  return 'B2';
}

function normalizeTextType(
  type: string
): 'essay' | 'article' | 'report' | 'review' | 'email' | 'proposal' | 'story' | 'formal_email' | 'informal_email' | 'formal_letter' | 'informal_letter' {
  const lower = (type || 'essay').toLowerCase();
  if (lower.includes('formal') && (lower.includes('letter') || lower.includes('email'))) {
    return 'formal_letter';
  }
  if (lower.includes('informal') && (lower.includes('letter') || lower.includes('email'))) {
    return 'informal_letter';
  }
  if (lower.includes('report')) return 'report';
  if (lower.includes('proposal')) return 'proposal';
  if (lower.includes('review')) return 'review';
  if (lower.includes('story')) return 'story';
  if (lower.includes('article')) return 'article';
  if (lower.includes('email') || lower.includes('letter')) return 'email';
  return 'essay';
}

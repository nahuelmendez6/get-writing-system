import { Evaluation, Mistake, EvaluationScores } from '../types';

/**
 * Generates a realistic simulated AI evaluation based on text input and Cambridge criteria.
 * Cambridge grades strictly in discrete integer marks from 0 to 5 for each criterion.
 * Maximum Cambridge score: 20 marks. Passing B2 standard: >= 12 marks (Band 3 average).
 */
export function generateMockAIEvaluation(submissionId: string, text: string): Evaluation {
  const words = text.trim().split(/\s+/).filter(Boolean);
  const wordCount = words.length;

  const sampleMistakes: Mistake[] = [];
  let correctedText = text;

  // Detect common simulated errors or generate plausible ones with departmental codes
  if (text.toLowerCase().includes('everyday') && !text.toLowerCase().includes('everyday life')) {
    sampleMistakes.push({
      id: `mst-${Date.now()}-1`,
      original: 'everyday',
      correction: 'every day',
      type: 'spelling',
      code: '[SP]',
      explanation: '[SP] Error ortográfico/léxico: Usa "every day" como locución adverbial de tiempo. "Everyday" es adjetivo.',
      impactLevel: 'minor',
      status: 'pending'
    });
    correctedText = correctedText.replace(/everyday/gi, 'every day');
  }

  if (text.toLowerCase().includes('have many') && (text.toLowerCase().includes('working from home have') || text.toLowerCase().includes('technology have'))) {
    sampleMistakes.push({
      id: `mst-${Date.now()}-2`,
      original: 'have many',
      correction: 'has many',
      type: 'grammar',
      code: '[GR]',
      explanation: '[GR] Concordancia sujeto-verbo: El sujeto gerundio ("working from home") es singular y requiere "has".',
      impactLevel: 'moderate',
      status: 'pending'
    });
    correctedText = correctedText.replace(/have many/gi, 'has many');
  }

  if (text.toLowerCase().includes("don't must") || text.toLowerCase().includes("doesn't must")) {
    sampleMistakes.push({
      id: `mst-${Date.now()}-3`,
      original: "don't must",
      correction: 'do not have to',
      type: 'grammar',
      code: '[WT] / [INF]',
      explanation: '[WT] / [INF] Error de modalidad y registro: En inglés la ausencia de obligación se expresa con "do not have to", nunca con "don\'t must". Cero contracciones en redacciones formales.',
      impactLevel: 'major',
      status: 'pending'
    });
    correctedText = correctedText.replace(/don't must/gi, 'do not have to');
  }

  if (text.toLowerCase().includes('for watch') || text.toLowerCase().includes('for to')) {
    sampleMistakes.push({
      id: `mst-${Date.now()}-4`,
      original: 'for watch',
      correction: 'to watch',
      type: 'grammar',
      code: '[GR]',
      explanation: '[GR] Infinitivo de propósito: Usa "to + infinitivo" en vez de "for + verbo base" (interferencia L1).',
      impactLevel: 'moderate',
      status: 'pending'
    });
    correctedText = correctedText.replace(/for watch/gi, 'to watch');
  }

  if (text.toLowerCase().includes('special effects was')) {
    sampleMistakes.push({
      id: `mst-${Date.now()}-5`,
      original: 'special effects was',
      correction: 'special effects were',
      type: 'grammar',
      code: '[GR]',
      explanation: '[GR] Concordancia sujeto-verbo: "Special effects" es plural y exige "were".',
      impactLevel: 'minor',
      status: 'pending'
    });
    correctedText = correctedText.replace(/special effects was/gi, 'special effects were');
  }

  if (sampleMistakes.length === 0) {
    sampleMistakes.push({
      id: `mst-${Date.now()}-def`,
      original: words[0] || 'However',
      correction: words[0] || 'However',
      type: 'style',
      code: '✓ Target Grammar',
      explanation: 'Uso apropiado de conector discursivo formal para estructurar párrafos.',
      impactLevel: 'minor',
      status: 'accepted'
    });
  }

  // Cambridge scale: discrete integer marks from 0 to 5
  // Severe length penalty on Content if words are very low
  let contentScore = 4;
  if (wordCount < 60) {
    contentScore = 1;
  } else if (wordCount < 100) {
    contentScore = 2;
  } else if (wordCount < 130) {
    contentScore = 3;
  } else if (wordCount >= 140) {
    contentScore = 4;
  }

  let commScore = wordCount >= 120 ? 4 : wordCount >= 80 ? 3 : 2;
  let orgScore = wordCount >= 90 ? 4 : 3;
  let langScore = sampleMistakes.length <= 1 ? 4 : sampleMistakes.length <= 3 ? 3 : 2;

  const totalMarks = contentScore + commScore + orgScore + langScore; // Sum out of 20
  const overallGrade = +(totalMarks / 2).toFixed(1); // Scaled to 0-10 for Spanish reports

  const scores: EvaluationScores = {
    content: contentScore,
    communicativeAchievement: commScore,
    organisation: orgScore,
    language: langScore,
    totalMarks,
    overallGrade,
    bandRationales: {
      content: contentScore === 4 
        ? `Band 4 Justification: All primary task points were covered clearly. Minor gap in supporting elaboration on the final argument prevents a full Band 5.`
        : contentScore === 2
        ? `Band 2 Justification: Severe brevity (${wordCount} words vs prompt requirement) limits task fulfillment. Prompt points are touched upon superficially.`
        : undefined,
      communicativeAchievement: commScore === 4
        ? `Band 4 Justification: The register is consistently formal and holds the target reader's attention well; minor colloquial slips.`
        : undefined,
      organisation: orgScore === 4
        ? `Band 4 Justification: Logical progression between paragraphs using transitional devices; minor mechanical linking.`
        : undefined,
      language: langScore === 4
        ? `Band 4 Justification: Good range of B2 vocabulary with accurate structures; slips (${sampleMistakes.map(m => `"${m.original}"`).slice(0, 2).join(', ')}) are non-impeding.`
        : undefined
    },
    // Legacy compatibility
    grammar: +(langScore * 2).toFixed(1),
    vocabulary: +(langScore * 2).toFixed(1),
    spellingPunctuation: 8.5,
    coherenceCohesion: +(orgScore * 2).toFixed(1),
    taskAchievement: +(contentScore * 2).toFixed(1),
  };

  return {
    id: `eval-${Date.now()}`,
    submissionId,
    originalText: text,
    correctedText,
    mistakes: sampleMistakes,
    scores,
    aiProposedScores: { ...scores },
    suggestedOverallGrade: overallGrade,
    generalFeedback: `The writing demonstrates a clear communicative intention with ${wordCount} words. Cambridge assessment awards ${totalMarks} / 20 marks (${totalMarks >= 12 ? 'Meets Cambridge B2 Standard' : 'Below Cambridge B2 Pass Threshold'}). Key areas for improvement include revising modal verb structures and expanding connective phrases to enhance coherence across paragraphs.`,
    recommendations: [
      'Expand connective phrases for smoother transitions between paragraphs (e.g. "Consequently", "On the other hand").',
      'Proofread carefully for subject-verb concord with complex or gerund subjects.',
      'Ensure compliance with the required minimum word count to fully develop all prompt points.'
    ],
    aiConfidence: 94,
    reviewedByTeacher: false,
    teacherNotes: 'Preliminary AI evaluation. Validate Cambridge bands and review highlighted slips before publishing to student.',
    changeLog: [
      {
        id: `chg-${Date.now()}-init`,
        timestamp: new Date().toISOString(),
        category: 'score',
        author: 'AI Assessment Engine',
        description: `Initial Cambridge analytical scores generated: Content ${contentScore}, Comm ${commScore}, Org ${orgScore}, Lang ${langScore} (Total: ${totalMarks}/20).`,
        newValue: `${totalMarks}/20`
      }
    ],
    contentChecklist: [
      { id: 'p1', label: 'Point 1: Work-life balance and commuting', covered: wordCount >= 70, notes: 'Addressed in paragraph 1' },
      { id: 'p2', label: 'Point 2: Teamwork & isolation', covered: wordCount >= 100, notes: 'Addressed in paragraph 2' },
      { id: 'p3', label: 'Point 3: Own idea (Hybrid model solution)', covered: wordCount >= 120, notes: 'Covered in conclusion' }
    ],
    checklistAudit: {
      'word_count': `${wordCount} palabras (Target: 140–190)`,
      'impersonal_tone': 'Passed',
      'contractions': sampleMistakes.some(m => m.code?.includes('INF')) ? 'Failed' : 'Passed',
      'paragraphing': 'Passed (>=2 sentences per paragraph)',
      'target_grammar': 'Passive Voice and Conditional structures identified',
    },
    suggestedRewrites: [
      {
        original: "In my opinion, working from home have many positive aspects, although it also brings some serious disadvantages.",
        suggestion: "It is widely acknowledged that telecommuting affords notable flexibility, although it introduces distinct operational challenges."
      },
      {
        original: "Firstly, people save a lot of time because they don't must commute to the office in crowded trains.",
        suggestion: "To begin with, professionals conserve valuable time since they are no longer required to endure congested daily commutes."
      }
    ],
    praiseHighlights: [
      "✓ Uso apropiado de estructura de contraste ('On the other hand')",
      "✓ Propuesta fundamentada en el párrafo de conclusión"
    ],
    c1LevelUpGoal: "Meta de Nivel: Incorporar inversión sintáctica ('Not only... but also...') y sustituir fillers informales por colocaciones académicas precisas.",
    correctionMode: 'b2_essay',
    updatedAt: new Date().toISOString()
  };
}

import { CalibratedPromptMode } from '../types';

export interface CalibratedPromptConfig {
  id: CalibratedPromptMode;
  name: string;
  level: 'B2' | 'C1';
  genre: string;
  wordRange: string;
  minWords: number;
  maxWords: number;
  badge: string;
  description: string;
  formalWall: boolean;
  goldenTicket: boolean;
  maxScore4: boolean;
  codes: string[];
}

export const CALIBRATED_PROMPTS: Record<string, CalibratedPromptConfig> = {
  b2_essay: {
    id: 'b2_essay',
    name: 'FCE Essay (Oct. Recalibration)',
    level: 'B2',
    genre: 'essay',
    wordRange: '140–190 palabras',
    minWords: 140,
    maxWords: 190,
    badge: 'Oct. Recalibration',
    description: 'Cero contracciones y cero "you/your". "We" permitido en intro/desarrollo. "I" solo en conclusión. Códigos departamentales obligatorios: [WW], [WT], [WO], [SP], [GR], [INF], (Spanglish), - short intro -. Tope estándar: Máx 4/5.',
    formalWall: true,
    goldenTicket: false,
    maxScore4: true,
    codes: ['[WW]', '[WT]', '[WO]', '[SP]', '[GR]', '[INF]', '[^]', '(Spanglish)', '(lifting from input)']
  },
  b2_review: {
    id: 'b2_review',
    name: 'FCE Review (Part 2)',
    level: 'B2',
    genre: 'review',
    wordRange: '140–190 palabras',
    minWords: 140,
    maxWords: 190,
    badge: 'Descriptive & Verdict',
    description: 'Título atractivo, adjetivos descriptivos y veredicto/recomendación final en el último párrafo. Registro informal a semi-formal. Contracciones y "you" permitidos. Tope estándar: Máx 4/5.',
    formalWall: false,
    goldenTicket: false,
    maxScore4: true,
    codes: ['[SP]', '[WO]', '[WW]', '[WT]', '[INF]', '[^]', '[P]', '[GR]']
  },
  b2_formal_letter: {
    id: 'b2_formal_letter',
    name: 'FCE Formal Letter / Email',
    level: 'B2',
    genre: 'formal_letter',
    wordRange: '140–190 palabras',
    minWords: 140,
    maxWords: 190,
    badge: 'Formal Salutations',
    description: 'Apertura y despedida formales ("Dear Sir/Madam,", "Yours faithfully,"). Declaración explícita del motivo en párrafo 1. Cero contracciones ni signos de exclamación.',
    formalWall: true,
    goldenTicket: false,
    maxScore4: true,
    codes: ['[SP]', '[WO]', '[WW]', '[WT]', '[INF]', '[^]', '[P]', '[GR]']
  },
  b2_informal_letter: {
    id: 'b2_informal_letter',
    name: 'FCE Informal Letter / Email',
    level: 'B2',
    genre: 'informal_letter',
    wordRange: '140–190 palabras',
    minWords: 140,
    maxWords: 190,
    badge: 'Friendly & Phrasal',
    description: 'Apertura amigable con referencia a carta anterior, phrasal verbs, contracciones esperadas, motivo para despedirse y pregunta abierta para incitar respuesta.',
    formalWall: false,
    goldenTicket: false,
    maxScore4: true,
    codes: ['[SP]', '[WO]', '[WW]', '[WT]', '[INF]', '[^]', '[P]', '[GR]']
  },
  b2_story: {
    id: 'b2_story',
    name: 'FCE Story (Part 2)',
    level: 'B2',
    genre: 'story',
    wordRange: '140–190 palabras',
    minWords: 140,
    maxWords: 190,
    badge: 'Narrative & Drama',
    description: 'Título obligatorio. Debe comenzar textualmente con la primera frase dada sin cambios. 4 párrafos de trama dramática, tenses pasados variados (Past Simple, Past Continuous, Past Perfect).',
    formalWall: false,
    goldenTicket: false,
    maxScore4: true,
    codes: ['[SP]', '[WO]', '[WW]', '[WT]', '[INF]', '[^]', '[P]', '[GR]']
  },
  b2_article: {
    id: 'b2_article',
    name: 'FCE Article (Part 2)',
    level: 'B2',
    genre: 'article',
    wordRange: '140–190 palabras',
    minWords: 140,
    maxWords: 190,
    badge: 'Magazine & Rhetoric',
    description: 'Título pegadizo. Introducción con pregunta retórica y enganche directo al lector. Estilo entretenido de revista, anécdotas personales, adjetivos fuertes/no graduables.',
    formalWall: false,
    goldenTicket: false,
    maxScore4: true,
    codes: ['[SP]', '[WO]', '[WW]', '[WT]', '[INF]', '[^]', '[P]', '[GR]']
  },
  c1_essay: {
    id: 'c1_essay',
    name: 'CAE Essay (The Formal Wall & Golden Ticket)',
    level: 'C1',
    genre: 'essay',
    wordRange: '220–260 palabras',
    minWords: 220,
    maxWords: 260,
    badge: 'The Formal Wall',
    description: '"The Formal Wall": cero contracciones, cero "you", "I" solo en conclusión. "The Golden Ticket": intento obligatorio de inversión sintáctica o pasiva impersonal para Banda 3+. Tope estándar: Máx 4/5.',
    formalWall: true,
    goldenTicket: true,
    maxScore4: true,
    codes: ['SP', 'WO', 'WW', 'WT', 'INF', '^', '✓ Inversion', '[Repetition]']
  },
  c1_report: {
    id: 'c1_report',
    name: 'CAE Report (Part 2)',
    level: 'C1',
    genre: 'report',
    wordRange: '220–260 palabras',
    minWords: 220,
    maxWords: 260,
    badge: 'Analytical & Headings',
    description: 'Título y subtítulos limpios separando secciones. Tono fáctico y analítico. Prospección retrospectiva con estadísticas/porcentajes y recomendación final.',
    formalWall: true,
    goldenTicket: false,
    maxScore4: true,
    codes: ['SP', 'WO', 'WW', 'WT', 'INF', '^', '✓ Passive/Stats']
  },
  c1_proposal: {
    id: 'c1_proposal',
    name: 'CAE Proposal (Part 2)',
    level: 'C1',
    genre: 'proposal',
    wordRange: '220–260 palabras',
    minWords: 220,
    maxWords: 260,
    badge: 'Persuasive & Future',
    description: 'Título y subtítulos objetivos sin dos puntos. Tono persuasivo prospectivo en futuro ("would benefit"). Cero contracciones ni informalidades ("kids").',
    formalWall: true,
    goldenTicket: false,
    maxScore4: true,
    codes: ['SP', 'WO', 'WW', 'WT', 'INF', 'GR', 'PUNCT', 'PREP', '^', '✓ Persuasive']
  },
  c1_review: {
    id: 'c1_review',
    name: 'CAE Review (Part 2)',
    level: 'C1',
    genre: 'review',
    wordRange: '220–260 palabras',
    minWords: 220,
    maxWords: 260,
    badge: 'Lexical Precision',
    description: 'Título sofisticado y veredicto claro. Guardarraíles de precisión léxica (basis vs base, friction vs fights). Pasiva de experiencia y subjuntivo.',
    formalWall: false,
    goldenTicket: false,
    maxScore4: true,
    codes: ['SP', 'WO', 'WW', 'WT', 'INF', 'P', '^', '✓ Descriptive']
  },
  c1_formal_letter: {
    id: 'c1_formal_letter',
    name: 'CAE Formal Letter / Email',
    level: 'C1',
    genre: 'formal_letter',
    wordRange: '220–260 palabras',
    minWords: 220,
    maxWords: 260,
    badge: 'Full Name Sign-off',
    description: 'Apertura formal y cierre con NOMBRE COMPLETO (Nombre + Apellido). Sin título. Registro que no ofenda (código CA/STYLE). Fórmulas modales avanzadas.',
    formalWall: true,
    goldenTicket: false,
    maxScore4: true,
    codes: ['SP', 'WO', 'WW', 'WT', 'INF', 'P', '^', 'FORM/STYLE', 'CA/STYLE']
  },
  c1_informal_letter: {
    id: 'c1_informal_letter',
    name: 'CAE Informal Letter / Email',
    level: 'C1',
    genre: 'informal_letter',
    wordRange: '220–260 palabras',
    minWords: 220,
    maxWords: 260,
    badge: 'Cleft & Natural Idiom',
    description: 'Apertura amigable y cierre solo con primer nombre. Sin título. Contracciones y "you" obligatorias (falta penalizada por rigidez). Cleft sentences e idioms.',
    formalWall: false,
    goldenTicket: false,
    maxScore4: true,
    codes: ['SP', 'WO', 'WW', 'WT', 'FORM', '^', '✓ Cleft/Phrasal']
  }
};

export function getCalibratedPrompt(mode?: string): CalibratedPromptConfig {
  if (mode && mode in CALIBRATED_PROMPTS) {
    return CALIBRATED_PROMPTS[mode as CalibratedPromptMode];
  }
  return CALIBRATED_PROMPTS['b2_essay'];
}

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
    wordRange: '140–190 words',
    minWords: 140,
    maxWords: 190,
    badge: 'Oct. Recalibration',
    description: 'Zero contractions and zero "you/your". "We" permitted in intro/body. "I" only in the conclusion. Mandatory departmental codes: [WW], [WT], [WO], [SP], [GR], [INF], (Spanglish), - short intro -. Standard cap: Max 4/5.',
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
    wordRange: '140–190 words',
    minWords: 140,
    maxWords: 190,
    badge: 'Descriptive & Verdict',
    description: 'Engaging title, descriptive adjectives, and a final verdict/recommendation in the closing paragraph. Informal to semi-formal register. Contractions and "you" permitted. Standard cap: Max 4/5.',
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
    wordRange: '140–190 words',
    minWords: 140,
    maxWords: 190,
    badge: 'Formal Salutations',
    description: 'Formal opening and sign-off ("Dear Sir/Madam,", "Yours faithfully,"). Explicit statement of purpose in paragraph 1. Zero contractions or exclamation marks.',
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
    wordRange: '140–190 words',
    minWords: 140,
    maxWords: 190,
    badge: 'Friendly & Phrasal',
    description: 'Friendly opening referencing a previous letter, phrasal verbs, expected contractions, reason for signing off, and an open question to encourage a reply.',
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
    wordRange: '140–190 words',
    minWords: 140,
    maxWords: 190,
    badge: 'Narrative & Drama',
    description: 'Mandatory title. Must begin verbatim with the given opening sentence without alterations. 4 paragraphs with a dramatic plot and varied past tenses (Past Simple, Past Continuous, Past Perfect).',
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
    wordRange: '140–190 words',
    minWords: 140,
    maxWords: 190,
    badge: 'Magazine & Rhetoric',
    description: 'Catchy title. Introduction with a rhetorical question and direct hook for the reader. Engaging magazine style, personal anecdotes, and strong/non-gradable adjectives.',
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
    wordRange: '220–260 words',
    minWords: 220,
    maxWords: 260,
    badge: 'The Formal Wall',
    description: '"The Formal Wall": zero contractions, zero "you", "I" only in the conclusion. "The Golden Ticket": mandatory attempt at syntactic inversion or impersonal passive for Band 3+. Standard cap: Max 4/5.',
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
    wordRange: '220–260 words',
    minWords: 220,
    maxWords: 260,
    badge: 'Analytical & Headings',
    description: 'Clean title and subheadings separating sections. Factual, analytical tone. Retrospective evaluation with statistics/percentages and a closing recommendation.',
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
    wordRange: '220–260 words',
    minWords: 220,
    maxWords: 260,
    badge: 'Persuasive & Future',
    description: 'Objective title and subheadings without colons. Persuasive forward-looking tone using future/conditional structures ("would benefit"). Zero contractions or colloquialisms ("kids").',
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
    wordRange: '220–260 words',
    minWords: 220,
    maxWords: 260,
    badge: 'Lexical Precision',
    description: 'Sophisticated title and clear verdict. Lexical precision guardrails (basis vs base, friction vs fights). Experiential passive and subjunctive structures.',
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
    wordRange: '220–260 words',
    minWords: 220,
    maxWords: 260,
    badge: 'Full Name Sign-off',
    description: 'Formal opening and sign-off with FULL NAME (First Name + Surname). No title. Tactful, non-offensive register (code CA/STYLE). Advanced modal phrasing.',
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
    wordRange: '220–260 words',
    minWords: 220,
    maxWords: 260,
    badge: 'Cleft & Natural Idiom',
    description: 'Friendly opening and sign-off with first name only. No title. Contractions and "you" required (omission penalised for stiffness). Cleft sentences and natural idioms.',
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

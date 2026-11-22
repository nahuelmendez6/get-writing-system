export type CambridgeExam = 'FCE' | 'CAE';

export type CambridgeCriterionKey = 'content' | 'communicativeAchievement' | 'organisation' | 'language';

export interface BandDescriptor {
  score: number;
  description: string;
}

export interface CriterionDefinition {
  key: CambridgeCriterionKey;
  name: string;
  shortName: string;
  color: string;
  badgeBg: string;
  badgeBorder: string;
  description: string;
  bands: {
    5: string;
    4: string;
    3: string;
    2: string;
    1: string;
    0: string;
  };
}

// Universal Content criterion common to ALL Cambridge general assessment scales (B1, B2, C1)
const UNIVERSAL_CONTENT_CRITERION = {
  key: 'content' as const,
  name: 'Content',
  shortName: 'Content',
  color: 'bg-emerald-600',
  badgeBg: 'bg-emerald-50 text-emerald-800',
  badgeBorder: 'border-emerald-200',
  description: 'Focuses on task fulfillment and informing the Target Reader (TR). Common across all Cambridge exam levels.',
  bands: {
    5: 'All content is relevant to the task. Target reader is fully informed. All prompt points fully answered with justification.',
    4: 'Band 4 (High Fulfillment): Performance shares features of Band 3 and Band 5. All main task points are addressed; minor gaps in supporting details or development.',
    3: 'Minor irrelevances and/or omissions may be present. Target reader is on the whole informed. All parts of task included with some support.',
    2: 'Band 2 (Partial Fulfillment): Performance shares features of Band 1 and Band 3. Significant omission or superficial mention of required points; reader minimally informed.',
    1: 'Irrelevances and misinterpretation of task may be present. Target reader is minimally informed. Key parts of task missing.',
    0: 'Band 0: Content is totally irrelevant. Target reader is not informed, or writing is unattempted / off-topic.'
  }
};

export const CAMBRIDGE_CRITERIA: Record<CambridgeExam, Record<CambridgeCriterionKey, CriterionDefinition>> = {
  CAE: {
    content: UNIVERSAL_CONTENT_CRITERION,
    communicativeAchievement: {
      key: 'communicativeAchievement',
      name: 'Communicative Achievement',
      shortName: 'Comm. Achievement',
      color: 'bg-indigo-600',
      badgeBg: 'bg-indigo-50 text-indigo-800',
      badgeBorder: 'border-indigo-200',
      description: 'Focuses on how appropriate the writing is for the task, register flexibility, and holding the Target Reader’s attention with complex ideas.',
      bands: {
        5: 'Communicates complex ideas effectively and with ease, fulfilling all communicative purposes and holding reader’s attention effortlessly with appropriate register.',
        4: 'Band 4: Shares features of Band 3 and Band 5. Effectively communicates both complex and straightforward ideas; register is consistent with minor stylistic slips.',
        3: "Communicates complex and straightforward ideas appropriately. Handwriting clear, style and register (formal, persuasive, friendly) appropriate to task. Uses conventions to hold TR's attention.",
        2: 'Band 2: Shares features of Band 1 and Band 3. Communicates straightforward ideas; struggles with the sophistication required for complex C1 arguments.',
        1: 'Communicates straightforward ideas. Basic register control; conventions of the communicative task are only partially observed.',
        0: 'Band 0: Below Band 1. Does not communicate ideas effectively or violates communicative purpose.'
      }
    },
    organisation: {
      key: 'organisation',
      name: 'Organisation',
      shortName: 'Organisation',
      color: 'bg-sky-600',
      badgeBg: 'bg-sky-50 text-sky-800',
      badgeBorder: 'border-sky-200',
      description: 'Focuses on logical structuring, paragraphing, and variety of sophisticated linking words and cohesive devices.',
      bands: {
        5: 'Well organised, coherent, using a variety of cohesive devices and organizational patterns with complete flexibility and ease.',
        4: 'Band 4: Shares features of Band 3 and Band 5. Logical progression throughout with varied linkers; minor lapses in transitional smoothness between paragraphs.',
        3: 'Organised, coherent, uses a variety of linkers and cohesive devices, layout appropriate to type of writing. Punctuation appropriate and clear.',
        2: 'Band 2: Shares features of Band 1 and Band 3. Generally structured into paragraphs but linking relies on basic or repetitive connectors.',
        1: 'Text is generally well organised, uses linking words and cohesive devices with noticeable repetition and limited variety.',
        0: 'Band 0: Below Band 1. Unorganised, lacks paragraphing or coherent structure.'
      }
    },
    language: {
      key: 'language',
      name: 'Language',
      shortName: 'Language',
      color: 'bg-amber-600',
      badgeBg: 'bg-amber-50 text-amber-800',
      badgeBorder: 'border-amber-200',
      description: 'Focuses on range of sophisticated vocabulary, syntactic complexity, and control (errors are non-impeding slips).',
      bands: {
        5: 'Uses a wide range of sophisticated vocabulary and complex grammatical structures with full flexibility and control; slips are rare and non-systemic.',
        4: 'Band 4: Shares features of Band 3 and Band 5. Ambitious use of C1 structures and idiomatic vocabulary; occasional minor inaccuracies with complex syntax.',
        3: 'Less common vocabulary used appropriately, uses a variety of simple and complex grammar with control. Spelling and punctuation accurate.',
        2: 'Band 2: Shares features of Band 1 and Band 3. Uses everyday vocabulary correctly; attempts at advanced structures result in visible grammatical errors.',
        1: 'Everyday vocabulary used appropriately, attempts less common vocabulary and grammar, errors do not impede communication.',
        0: 'Band 0: Below Band 1. Severe density of linguistic errors that impede communication throughout.'
      }
    }
  },
  FCE: {
    content: UNIVERSAL_CONTENT_CRITERION,
    communicativeAchievement: {
      key: 'communicativeAchievement',
      name: 'Communicative Achievement',
      shortName: 'Comm. Achievement',
      color: 'bg-indigo-600',
      badgeBg: 'bg-indigo-50 text-indigo-800',
      badgeBorder: 'border-indigo-200',
      description: 'Focuses on task conventions, appropriate register (formal/informal), clarity, and holding the Target Reader’s attention.',
      bands: {
        5: 'Produces text that communicates straightforward and complex ideas appropriately and effectively, using conventions of the task to hold the target reader’s attention.',
        4: 'Band 4: Shares features of Band 3 and Band 5. Communicates ideas clearly and sustains an appropriate formal or semi-formal register throughout; minor informal slips.',
        3: 'Communicates straightforward ideas, easy to follow. Style and register (e.g. formal essay, email, or review) appropriate to task.',
        2: 'Band 2: Shares features of Band 1 and Band 3. Expresses basic ideas but tone is inconsistent or register lapses into overly informal spoken English.',
        1: 'Communicates basic ideas, not very easy to follow. Conventions of the communicative task are only partially fulfilled.',
        0: 'Band 0: Below Band 1. Does not communicate intended message to target reader.'
      }
    },
    organisation: {
      key: 'organisation',
      name: 'Organisation',
      shortName: 'Organisation',
      color: 'bg-sky-600',
      badgeBg: 'bg-sky-50 text-sky-800',
      badgeBorder: 'border-sky-200',
      description: 'Focuses on clear paragraphing, logical progression of arguments, and cohesive devices.',
      bands: {
        5: 'Text is well organised and coherent, using a variety of cohesive devices and organisational patterns to generally good effect.',
        4: 'Band 4: Shares features of Band 3 and Band 5. Clear paragraph structure and logical sequence of points; connects ideas smoothly with only minor mechanical linking.',
        3: 'Organised and coherent, uses some linkers and cohesive devices (Furthermore, In conclusion, On the one hand) appropriate to task. Paragraphing is clear.',
        2: 'Band 2: Shares features of Band 1 and Band 3. Paragraph breaks present but ideas within paragraphs jump abruptly; uses repetitive linkers.',
        1: 'Uses only basic linkers (and, but, so), layout is haphazard, and/or not appropriate to the task.',
        0: 'Band 0: Below Band 1. Total lack of organization or connection between sentences.'
      }
    },
    language: {
      key: 'language',
      name: 'Language',
      shortName: 'Language',
      color: 'bg-amber-600',
      badgeBg: 'bg-amber-50 text-amber-800',
      badgeBorder: 'border-amber-200',
      description: 'Focuses on control of simple and complex grammar, range of vocabulary, and spelling accuracy.',
      bands: {
        5: 'Uses a range of everyday and less common vocabulary appropriately. Uses a range of simple and complex grammatical forms with control and flexibility. Errors are slips.',
        4: 'Band 4: Shares features of Band 3 and Band 5. Good lexical repertoire with attempts at B2 collocations; shows control of complex sentences with occasional minor errors.',
        3: 'Everyday vocabulary used appropriately, attempts less common vocabulary and grammar, errors do not impede communication. Spelling and punctuation are generally accurate.',
        2: 'Band 2: Shares features of Band 1 and Band 3. Adequate basic vocabulary but frequent slips in subject-verb agreement or verb tenses when attempting complex ideas.',
        1: 'Noticeable errors, although the reader can understand the general meaning. Repetition of basic language and limited vocabulary.',
        0: 'Band 0: Below Band 1. Errors are so pervasive that meaning is completely lost.'
      }
    }
  }
};

/**
 * Returns the relevant Cambridge exam type ('CAE' or 'FCE') based on CEFR level or exam string.
 */
export function getExamTypeFromLevel(cefrLevel?: string): CambridgeExam {
  if (!cefrLevel) return 'FCE';
  const upper = cefrLevel.toUpperCase();
  if (upper === 'C1' || upper === 'C2' || upper.includes('CAE') || upper.includes('ADVANCED')) {
    return 'CAE';
  }
  return 'FCE';
}

/**
 * Get band description for a given discrete Cambridge band score (0 to 5).
 * Cambridge grades strictly in discrete integer bands: 0, 1, 2, 3, 4, 5.
 */
export function getBandDescription(
  exam: CambridgeExam, 
  criterionKey: CambridgeCriterionKey, 
  score: number,
  customRationale?: string
): string {
  if (customRationale) return customRationale;

  const crit = CAMBRIDGE_CRITERIA[exam]?.[criterionKey];
  if (!crit) return '';

  const rounded = Math.max(0, Math.min(5, Math.round(score)));

  if (rounded === 5) return crit.bands[5];
  if (rounded === 4) return crit.bands[4];
  if (rounded === 3) return crit.bands[3];
  if (rounded === 2) return crit.bands[2];
  if (rounded === 1) return crit.bands[1];
  return crit.bands[0];
}

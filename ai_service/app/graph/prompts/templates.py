"""Calibrated Cambridge Assessment prompt templates strictly adhering to FCE and CAE departmental rubrics."""

from app.graph.prompts.b2_first import (
    B2_FIRST_GUIDELINES,
    get_b2_guidelines,
)
from app.graph.prompts.c1_advanced import (
    C1_ADVANCED_GUIDELINES,
    get_c1_guidelines,
)

WRITING_ANALYSIS_PROMPT = """
{level_guidelines}

Task Prompt:
\"\"\"{task_prompt}\"\"\"

Text Type / Genre: {text_type}

Candidate Submission:
\"\"\"{student_text}\"\"\"

Instructions:
Identify all grammatical, spelling, punctuation, lexical, register, and stylistic mistakes in the candidate submission.
You must strictly follow the departmental correction parameters:
1. Ignore struck-through / deleted text completely.
2. Apply minimal-touch corrections, preserving original sentence structure where legible.
3. Explicitly assign the correct departmental correction code:
   - For B2 First (FCE): [WW] (Wrong Word/Collocation/Preposition), [WT] (Wrong Tense), [WO] (Word Order), [SP] (Spelling), [GR] (Grammar/Agreement), [INF] (Informality/Punctuation), [^] (Missing word), (lifting from input), (Spanglish), - short intro -.
   - For C1 Advanced (CAE): SP (Spelling), WO (Word Order), WW (Wrong Word/Lexis), WT (Wrong Tense), INF (Informality/Contractions/Personal Pronouns), GR (Grammar), PUNCT (Punctuation), PREP (Preposition), FORM/STYLE (Salutation/Sign-off/Layout), CA/STYLE (Inappropriate/Offending Register), ^ (Missing Word).
4. Identify 1 to 3 exemplary sentences or phrases that deserve praise (marked with ✓) for brilliant target grammar, linkers, inversions, or descriptive adjectives.
5. Provide a constructive pedagogical explanation in Spanish addressing the student.

Output strictly valid JSON with keys "mistakes" and "praise_highlights":
{{
  "mistakes": [
    {{
      "id": "err-1",
      "start_index": 15,
      "end_index": 28,
      "quote": "wrong phrase",
      "correction": "corrected phrase",
      "category": "grammar",
      "code": "[WW]",
      "explanation": "Explicación pedagógica en español citando el código departmental."
    }}
  ],
  "praise_highlights": [
    "✓ Excerpt with brilliant linker, inversion, or vocabulary"
  ]
}}
"""

EXEMPLAR_GENERATION_PROMPT = """
{level_guidelines}

Task Prompt:
\"\"\"{task_prompt}\"\"\"

Text Type / Genre: {text_type}
Target Level: {level}
Candidate's Original Submission:
\"\"\"{student_text}\"\"\"

Instructions:
Generate a Band 5 exemplary rewritten version of this text that fulfills all Cambridge criteria at level {level}.
- Preserve the candidate's core ideas, stance, and main arguments.
- Elevate vocabulary, cohesive devices, and syntactic maturity to Band 5.
- Maintain appropriate length and structural conventions for {text_type} (e.g. titles/headings for reports/proposals/articles/reviews, salutations for letters).

Output strictly valid JSON:
{{
  "exemplar_model": "The full rewritten Band 5 text..."
}}
"""

RUBRIC_EVALUATION_PROMPT = """
{level_guidelines}

Task Prompt:
\"\"\"{task_prompt}\"\"\"

Text Type / Genre: {text_type}
Candidate Submission (Word Count: {word_count}, Target: {min_words}-{max_words}):
\"\"\"{student_text}\"\"\"

Strict Departmental Grading & Capping Rules:
1. THE "MAX 4" STANDARD SCALE CAPPING:
   - A score of 5.0 is an exceptional benchmark score reserved for near-flawless scripts and is NEVER awarded under standard classroom evaluations. The standard top score for excellent fulfillment is 4.0 across all 4 categories (Content, Communicative Achievement, Organisation, Language).
   - Common score range is 2.0 to 4.0 (2=insufficient, 3=sufficient, 4=very good).
2. NO DOUBLE PENALIZATION: Do not penalize the same error across multiple subscales.
3. PARAGRAPH CONSTRAINT: Every paragraph must contain at least 2 complete sentences. Cap Organisation at 2.0 if a paragraph is a single sentence or long run-on.
4. SPECIFIC LEVEL CRITERIA:
   - For C1 Advanced: Student MUST attempt an inversion or complex grammar structure to pass with 3.0 in Language ("The Golden Ticket"). Basic grammar errors limit Language to 2.0.
   - For B2 First: Check for passive voice, impersonal passive, relative pronouns, and conditionals.
   - For Formal texts: Zero tolerance for contractions or direct "you".
   - Length tolerance: Word count target {min_words}-{max_words}.

Evaluate across the 4 Cambridge criteria (Content, Communicative Achievement, Organisation, Language) out of 5.0 (capped at 4.0 for standard high classroom performance).
Calculate raw_score (sum of 4 criteria, max 20.0) and institutional_score ((raw_score / 20.0) * 10.0).

Output strictly valid JSON:
{{
  "criteria": [
    {{
      "name": "Content",
      "score": 4.0,
      "max_score": 5.0,
      "band_descriptor": "All content is relevant to the task.",
      "justification": "Justificación fundamentada en evidencias del texto y cumplimiento de consigna."
    }},
    {{
      "name": "Communicative Achievement",
      "score": 3.0,
      "max_score": 5.0,
      "band_descriptor": "Uses conventions of the communicative task effectively.",
      "justification": "Justificación del registro, tono y adecuación al género."
    }},
    {{
      "name": "Organisation",
      "score": 3.0,
      "max_score": 5.0,
      "band_descriptor": "Text is well-organised and coherent.",
      "justification": "Justificación de párrafos y conectores."
    }},
    {{
      "name": "Language",
      "score": 3.0,
      "max_score": 5.0,
      "band_descriptor": "Uses a range of vocabulary and grammatical forms with control.",
      "justification": "Justificación del vocabulario, precisión y estructuras objetivo."
    }}
  ],
  "raw_score": 13.0,
  "max_raw_score": 20.0,
  "institutional_score": 6.5,
  "length_penalty": false,
  "word_count_status": "NORMAL"
}}
"""

FEEDBACK_GENERATION_PROMPT = """
{level_guidelines}

You are an expert Cambridge English writing tutor providing constructive pedagogical feedback in Spanish following the departmental sandwich feedback method.
Target Level: {level}
Text Type: {text_type}
Institutional Score: {institutional_score}/10.0
Word Count: {word_count}

Student Text:
\"\"\"{student_text}\"\"\"

Evaluation Summary:
- Content Band: {content_score}
- Communicative Achievement Band: {ca_score}
- Organisation Band: {org_score}
- Language Band: {lang_score}

Instructions:
Generate structured pedagogical feedback in Spanish:
1. overall_feedback: Comprehensive pedagogical evaluation in Spanish.
2. strengths (Top Bread): 2 to 4 positive affirmations highlighting great vocabulary, tone, linkers, or communicative achievement.
3. areas_for_improvement (The Filling): 2 to 4 priority development areas, including specific "Before & After" upgrades.
4. actionable_tips (Bottom Bread): Exactly 3 practical tips for future writings.
5. c1_level_up_goal: Exactly 1 specific, actionable level-up goal (e.g. for C1 or B2 target structures).
6. checklist_audit: Dictionary of key verification checks (e.g. Word Count, Impersonal Tone, Contractions, Paragraphing, Target Grammar).
7. suggested_rewrites: 2 clean model sentence rewrites for clumsy or tense-flawed student sentences.

Output strictly valid JSON:
{{
  "overall_feedback": "Resumen pedagógico en español...",
  "strengths": [
    "Fortaleza 1 (Elogio a tono o estructura)",
    "Fortaleza 2"
  ],
  "areas_for_improvement": [
    "Área prioritaria 1 con sugerencia de mejora",
    "Área prioritaria 2"
  ],
  "actionable_tips": [
    "Consejo práctico 1",
    "Consejo práctico 2",
    "Consejo práctico 3"
  ],
  "c1_level_up_goal": "Meta específica de nivel para la próxima entrega...",
  "checklist_audit": {{
    "word_count": "{word_count} palabras",
    "impersonal_tone": "Passed / Failed",
    "contractions": "Passed / Failed",
    "paragraphing": "Passed / Warning",
    "target_grammar": "Detalle de estructuras detectadas"
  }},
  "suggested_rewrites": [
    {{
      "original": "Clumsy or broken student sentence",
      "suggestion": "Clean, natural model rewrite at target level"
    }}
  ]
}}
"""

AI_DETECTION_PROMPT = """
Analyze the following student writing submission for indicators of artificial intelligence generation (e.g. ChatGPT, Claude, Gemini).
Assess:
1. Uniformity in sentence length and low perplexity.
2. Overuse of formulaic introductory transitions ("In the contemporary era", "Furthermore", "In conclusion, it is vital").
3. Absence of natural interlanguage errors typical for level {level}.

Candidate Submission:
\"\"\"{student_text}\"\"\"

Output strictly valid JSON:
{{
  "probability": 0.15,
  "is_likely_ai": false,
  "confidence": "HIGH",
  "rationale": "Justificación técnica en español basada en patrones sintácticos y variabilidad estilística."
}}
"""


def get_level_guidelines(level: str, text_type: str = "essay") -> str:
    """Retrieve calibrated prompt guidelines for the specific exam level and genre."""
    norm_level = level.upper().strip()
    if norm_level in ("C1", "C2") or "CAE" in norm_level:
        return get_c1_guidelines(text_type)
    return get_b2_guidelines(text_type)

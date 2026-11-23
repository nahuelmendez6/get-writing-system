from typing import Any, Literal

from app.core.config import settings
from app.core.llm_client import get_llm_client
from app.core.logging import logger
from app.graph.prompts.templates import (
    RUBRIC_EVALUATION_PROMPT,
    get_level_guidelines,
)
from app.graph.state import EvaluationState

# Cambridge Band Descriptors by Level and Criterion
CAMBRIDGE_DESCRIPTORS: dict[str, dict[str, dict[int, str]]] = {
    "B1": {
        "Content": {
            5: "All content is relevant to the task. Target reader is fully informed.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Minor irrelevances may be present. Target reader is on the whole informed.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Irrelevances and misinterpretations present. Target reader minimally informed.",
            0: "Content is totally irrelevant.",
        },
        "Communicative Achievement": {
            5: "Uses conventions of communicative task effectively to hold reader's attention and communicate everyday ideas.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Uses conventions of communicative task to hold reader's attention and communicate simple ideas.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Produces text that communicates basic ideas in very simple ways.",
            0: "Performance below Band 1.",
        },
        "Organisation": {
            5: "Text is connected and coherent, using basic linking words and cohesive devices.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Text is generally connected and coherent, using basic linking words.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Text is connected using very basic connectors (and, but, because).",
            0: "Performance below Band 1.",
        },
        "Language": {
            5: "Uses everyday vocabulary appropriately with control of simple grammatical forms.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Uses basic vocabulary and simple grammatical forms with reasonable control.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Uses isolated words and phrases with frequent grammatical slips.",
            0: "Performance below Band 1.",
        },
    },
    "B2": {
        "Content": {
            5: "All content is relevant to the task. Target reader is fully informed.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Minor irrelevances and/or omissions may be present. Target reader is on the whole informed.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Irrelevances and/or misinterpretation of task may be present. Target reader is minimally informed.",
            0: "Content is totally irrelevant. Target reader is not informed.",
        },
        "Communicative Achievement": {
            5: (
                "Uses the conventions of the communicative task effectively to hold the "
                "target reader's attention and communicate straightforward and complex ideas, as appropriate."
            ),
            4: "Performance shares features of Bands 3 and 5.",
            3: (
                "Uses the conventions of the communicative task to hold the target reader's "
                "attention and communicate straightforward ideas."
            ),
            2: "Performance shares features of Bands 1 and 3.",
            1: "Produces text that communicates simple ideas in simple ways.",
            0: "Performance below Band 1.",
        },
        "Organisation": {
            5: (
                "Text is well-organised and coherent, using a variety of cohesive devices "
                "and organisational patterns to generally good effect."
            ),
            4: "Performance shares features of Bands 3 and 5.",
            3: (
                "Text is generally well-organised and coherent, using a variety of linking "
                "words and cohesive devices."
            ),
            2: "Performance shares features of Bands 1 and 3.",
            1: (
                "Text is connected and coherent, using basic linking words and a limited "
                "number of cohesive devices."
            ),
            0: "Performance below Band 1.",
        },
        "Language": {
            5: (
                "Uses a range of everyday vocabulary, including less common lexis, appropriately. "
                "Uses a range of simple and complex grammatical forms with control and flexibility. "
                "Occasional errors may be present but do not impede communication."
            ),
            4: "Performance shares features of Bands 3 and 5.",
            3: (
                "Uses everyday vocabulary appropriately, with occasional inappropriate choice "
                "of less common lexis. Uses a range of simple and some complex grammatical forms "
                "with a good degree of control. Errors do not impede communication."
            ),
            2: "Performance shares features of Bands 1 and 3.",
            1: (
                "Uses basic vocabulary appropriately of isolated words and phrases. Uses simple "
                "grammatical forms with a degree of control. Errors may impede meaning at times."
            ),
            0: "Performance below Band 1.",
        },
    },
    "C1": {
        "Content": {
            5: "All content is relevant to the task. Target reader is fully informed.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Minor irrelevances and/or omissions may be present. Target reader is on the whole informed.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Irrelevances and/or misinterpretation of task may be present. Target reader is minimally informed.",
            0: "Content is totally irrelevant. Target reader is not informed.",
        },
        "Communicative Achievement": {
            5: (
                "Uses the conventions of the communicative task with sufficient flexibility "
                "to communicate complex ideas in an effective way, holding the target reader's "
                "attention with ease, fulfilling all communicative purposes."
            ),
            4: "Performance shares features of Bands 3 and 5.",
            3: (
                "Uses the conventions of the communicative task effectively to hold the "
                "target reader's attention and communicate straightforward and complex ideas, as appropriate."
            ),
            2: "Performance shares features of Bands 1 and 3.",
            1: (
                "Uses the conventions of the communicative task to hold the target "
                "reader's attention and communicate straightforward ideas."
            ),
            0: "Performance below Band 1.",
        },
        "Organisation": {
            5: (
                "Text is a well-organised, coherent whole, using a variety of cohesive devices "
                "and organisational patterns with flexibility."
            ),
            4: "Performance shares features of Bands 3 and 5.",
            3: (
                "Text is well-organised and coherent, using a variety of cohesive devices "
                "and organisational patterns to generally good effect."
            ),
            2: "Performance shares features of Bands 1 and 3.",
            1: (
                "Text is generally well-organised and coherent, using a variety of linking "
                "words and cohesive devices."
            ),
            0: "Performance below Band 1.",
        },
        "Language": {
            5: (
                "Uses a wide range of vocabulary, including less common lexis, with fluency, "
                "precision and sophistication. Uses a wide range of simple and complex grammatical "
                "forms with full control, flexibility and stylistic subtlety. Minor slips may be present."
            ),
            4: "Performance shares features of Bands 3 and 5.",
            3: (
                "Uses a range of vocabulary, including less common lexis, appropriately. "
                "Uses a range of simple and complex grammatical forms with control and flexibility. "
                "Occasional errors may be present but do not impede communication."
            ),
            2: "Performance shares features of Bands 1 and 3.",
            1: (
                "Uses everyday vocabulary appropriately, with occasional inappropriate choice "
                "of less common lexis. Uses a range of simple and some complex grammatical forms."
            ),
            0: "Performance below Band 1.",
        },
    },
    "C2": {
        "Content": {
            5: "All content is relevant to the task. Target reader is fully informed and engaged with profound insights.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Content is relevant to the task with minor omissions.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Task minimally fulfilled with frequent digressions.",
            0: "Content is totally irrelevant.",
        },
        "Communicative Achievement": {
            5: "Demonstrates complete command of conventions of the task, communicating with subtlety, flair, and sophistication.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Uses conventions of the communicative task effectively to communicate complex ideas.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Communicates straightforward ideas with limited flexibility.",
            0: "Performance below Band 1.",
        },
        "Organisation": {
            5: "Text is an elegantly organized, seamless whole, deploying an effortless range of cohesive devices.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Text is a well-organised, coherent whole, using varied cohesive devices with flexibility.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Text is generally well-organised using standard connectors.",
            0: "Performance below Band 1.",
        },
        "Language": {
            5: "Demonstrates a comprehensive command of extensive vocabulary with native-like idiom, precision, and stylistic mastery.",
            4: "Performance shares features of Bands 3 and 5.",
            3: "Uses a wide range of vocabulary, including less common lexis, with fluency and control.",
            2: "Performance shares features of Bands 1 and 3.",
            1: "Uses a range of everyday vocabulary appropriately with some complex forms.",
            0: "Performance below Band 1.",
        },
    },
}


def check_length_penalty(
    word_count: int,
    min_words: int | None,
    max_words: int | None,
    tolerance_pct: float = 0.10,
) -> tuple[bool, Literal["NORMAL", "TOO_SHORT", "TOO_LONG"]]:
    """Evaluates whether the word count deviates more than +-10% from the boundaries."""
    if min_words is not None:
        lower_bound = int(min_words * (1.0 - tolerance_pct))
        if word_count < lower_bound:
            return True, "TOO_SHORT"

    if max_words is not None:
        upper_bound = int(max_words * (1.0 + tolerance_pct))
        if word_count > upper_bound:
            return True, "TOO_LONG"

    return False, "NORMAL"


def evaluate_rubric_deterministic(
    text: str,
    level: str,
    text_type: str,
    word_count: int,
    min_words: int | None,
    max_words: int | None,
    mistakes_count: int,
) -> dict[str, Any]:
    """Calibrated evaluation across Cambridge standards adhering to departmental thresholds."""
    norm_level = level.upper()
    if norm_level not in CAMBRIDGE_DESCRIPTORS:
        norm_level = "B2"

    descriptors = CAMBRIDGE_DESCRIPTORS[norm_level]
    length_penalty, word_status = check_length_penalty(word_count, min_words, max_words)

    # Textual features
    words = text.split()
    avg_word_len = sum(len(w.strip(".,!?;:\"'()")) for w in words) / max(len(words), 1)
    paragraphs = [p for p in text.split("\n") if p.strip()]
    para_count = len(paragraphs)
    has_headers = (
        any(":" in p.split("\n")[0] for p in paragraphs) or "Introduction" in text
    )

    linking_cues = [
        "furthermore",
        "moreover",
        "on the one hand",
        "on the other hand",
        "consequently",
        "firstly",
        "secondly",
        "to conclude",
        "in conclusion",
        "nevertheless",
        "in addition",
        "first of all",
        "similarly",
        "therefore",
    ]
    has_linkers = any(cue in text.lower() for cue in linking_cues)

    # 1. Content Evaluation
    if norm_level == "C2":
        content_score = 4.0 if length_penalty else 5.0
    elif norm_level == "C1":
        content_score = 3.5 if length_penalty else 4.5
    elif norm_level == "B2":
        content_score = 3.5 if length_penalty else (4.5 if word_count >= 140 else 4.0)
    else:  # B1
        content_score = 3.0 if length_penalty else 4.0

    if length_penalty:
        if word_status == "TOO_SHORT":
            content_justification = (
                f"El texto cuenta con {word_count} palabras, por debajo del límite mínimo "
                f"permitido ({min_words} palabras con tolerancia del 10%). Se aplica penalización por brevedad."
            )
        else:
            content_justification = (
                f"El texto cuenta con {word_count} palabras, superando el límite máximo "
                f"establecido ({max_words} palabras con tolerancia del 10%). Se penaliza la redundancia."
            )
    else:
        content_justification = (
            "Se responden adecuadamente los puntos principales de la consigna. "
            "El lector meta queda informado sobre el propósito comunicativo."
        )

    # 2. Communicative Achievement Evaluation (not affected by length penalty)
    if norm_level == "C2":
        ca_score = 5.0
    elif norm_level == "C1":
        ca_score = 4.5 if (has_headers or has_linkers or avg_word_len >= 4.8) else 4.0
    elif norm_level == "B2":
        ca_score = 4.5 if (has_linkers or avg_word_len >= 4.4) else 4.0
    else:  # B1
        ca_score = 4.0 if (avg_word_len >= 3.8 or para_count >= 2) else 3.5

    ca_justification = (
        "El registro y tono son consistentes con la tipología textual solicitada. "
        "Mantiene el interés del lector meta mediante fórmulas de cortesía y estilo apropiados."
    )

    # 3. Organisation Evaluation
    if norm_level == "C2":
        org_score = 5.0
    elif norm_level == "C1":
        org_score = 4.5 if (para_count >= 3 or has_headers or has_linkers) else 4.0
    elif norm_level == "B2":
        org_score = 4.5 if (para_count >= 3 and has_linkers) else 4.0
    else:  # B1
        org_score = 4.0 if para_count >= 2 else 3.5

    org_justification = (
        "Estructura organizada en párrafos lógicos con uso adecuado de conectores "
        "y recursos cohesivos adaptados al nivel."
    )

    # 4. Language Evaluation
    if mistakes_count == 0:
        if norm_level == "C2":
            lang_score = 5.0
        elif norm_level == "C1":
            lang_score = 4.5
        elif norm_level == "B2":
            lang_score = 4.5 if avg_word_len >= 4.4 else 4.0
        else:  # B1
            lang_score = 4.0
        lang_justification = (
            "Demuestra un control lingüístico sólido con estructuras variadas "
            "y ausencia de errores significativos."
        )
    elif mistakes_count <= 2:
        if norm_level == "C2":
            lang_score = 4.5
        elif norm_level == "C1":
            lang_score = 4.0
        elif norm_level == "B2":
            lang_score = 3.5 if avg_word_len < 4.4 else 4.0
        else:  # B1
            lang_score = 3.5
        lang_justification = (
            f"Se identificaron {mistakes_count} errores menores que no dificultan "
            "la comprensión global del texto. Demuestra buen control gramatical y léxico."
        )
    elif mistakes_count <= 5:
        lang_score = 3.0
        lang_justification = (
            f"Se detectaron {mistakes_count} imprecisiones léxicas y gramaticales. "
            "Aunque no impiden la comunicación, limitan la flexibilidad de las estructuras."
        )
    else:
        lang_score = 2.0
        lang_justification = (
            f"Presencia notable de {mistakes_count} errores sintácticos y ortográficos "
            "que requieren revisión para asegurar la precisión requerida en el nivel."
        )

    # Safety bounds [0.0, 5.0]
    content_score = max(0.0, min(5.0, content_score))
    ca_score = max(0.0, min(5.0, ca_score))
    org_score = max(0.0, min(5.0, org_score))
    lang_score = max(0.0, min(5.0, lang_score))

    def safe_descriptor(crit: str, score: float) -> str:
        idx = int(round(score))
        return descriptors.get(crit, {}).get(idx, f"Band {score}")

    criteria_list = [
        {
            "name": "Content",
            "score": content_score,
            "max_score": 5.0,
            "band_descriptor": safe_descriptor("Content", content_score),
            "justification": content_justification,
        },
        {
            "name": "Communicative Achievement",
            "score": ca_score,
            "max_score": 5.0,
            "band_descriptor": safe_descriptor("Communicative Achievement", ca_score),
            "justification": ca_justification,
        },
        {
            "name": "Organisation",
            "score": org_score,
            "max_score": 5.0,
            "band_descriptor": safe_descriptor("Organisation", org_score),
            "justification": org_justification,
        },
        {
            "name": "Language",
            "score": lang_score,
            "max_score": 5.0,
            "band_descriptor": safe_descriptor("Language", lang_score),
            "justification": lang_justification,
        },
    ]

    raw_score = round(content_score + ca_score + org_score + lang_score, 2)
    institutional_score = round((raw_score / 20.0) * 10.0, 2)

    return {
        "criteria": criteria_list,
        "raw_score": raw_score,
        "max_raw_score": 20.0,
        "institutional_score": institutional_score,
        "length_penalty": length_penalty,
        "word_count_status": word_status,
    }


async def rubric_eval_node(state: EvaluationState) -> dict[str, Any]:
    """Evaluates student writing against Cambridge 4-band criteria."""
    text = state.get("sanitized_text", state.get("student_text", ""))
    level = state.get("level", "B2")
    text_type = state.get("text_type", "essay")
    task_prompt = state.get("task_prompt", "Cambridge Writing Assessment Task")
    guidelines = state.get("context_guidelines") or get_level_guidelines(level, text_type)
    word_count = state.get("word_count", len(text.split()))
    min_words = state.get("min_words", 140 if level.upper() == "B2" else 220)
    max_words = state.get("max_words", 190 if level.upper() == "B2" else 260)
    mistakes = state.get("mistakes", [])

    logger.info(
        "Running rubric_eval_node for submission %s (level=%s, type=%s, words=%d, provider=%s)",
        state.get("submission_id"),
        level,
        text_type,
        word_count,
        settings.LLM_PROVIDER,
    )

    if settings.LLM_PROVIDER == "mock" or not text.strip():
        eval_result = evaluate_rubric_deterministic(
            text=text,
            level=level,
            text_type=text_type,
            word_count=word_count,
            min_words=min_words,
            max_words=max_words,
            mistakes_count=len(mistakes),
        )
        return {"rubric_evaluation": eval_result}

    try:
        client = get_llm_client()
        prompt = RUBRIC_EVALUATION_PROMPT.format(
            level_guidelines=guidelines,
            task_prompt=task_prompt,
            text_type=text_type,
            level=level,
            word_count=word_count,
            min_words=min_words or 140,
            max_words=max_words or 190,
            student_text=text,
        )
        data = await client.generate_json(prompt, temperature=0.2)
        criteria = data.get("criteria", [])
        if len(criteria) == 4 and "raw_score" in data and "institutional_score" in data:
            valid_criteria: list[dict[str, Any]] = []
            for c in criteria:
                raw_score_val = float(c.get("score", 3.0))
                # Safety clamp [0.0, 5.0]
                capped_score = max(0.0, min(5.0, raw_score_val))
                valid_criteria.append(
                    {
                        "name": str(c.get("name", "")),
                        "score": round(capped_score, 2),
                        "max_score": 5.0,
                        "band_descriptor": str(c.get("band_descriptor", "")),
                        "justification": str(c.get("justification", "")),
                    }
                )
            raw_score = round(sum(c["score"] for c in valid_criteria), 2)
            institutional_score = round((raw_score / 20.0) * 10.0, 2)
            return {
                "rubric_evaluation": {
                    "criteria": valid_criteria,
                    "raw_score": raw_score,
                    "max_raw_score": 20.0,
                    "institutional_score": institutional_score,
                    "length_penalty": bool(data.get("length_penalty", False)),
                    "word_count_status": str(data.get("word_count_status", "NORMAL")),
                }
            }

        eval_result = evaluate_rubric_deterministic(
            text=text,
            level=level,
            text_type=text_type,
            word_count=word_count,
            min_words=min_words,
            max_words=max_words,
            mistakes_count=len(mistakes),
        )
        return {"rubric_evaluation": eval_result}

    except Exception as exc:
        logger.error(
            "LLM rubric evaluation failed for %s: %s. Using deterministic fallback.",
            state.get("submission_id"),
            exc,
        )
        eval_result = evaluate_rubric_deterministic(
            text=text,
            level=level,
            text_type=text_type,
            word_count=word_count,
            min_words=min_words,
            max_words=max_words,
            mistakes_count=len(mistakes),
        )
        return {"rubric_evaluation": eval_result}

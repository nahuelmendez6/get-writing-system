"""Unit tests verifying strict adherence to departmental FIRST and CAE calibrated prompts."""

import pytest
from app.graph.prompts.b2_first import (
    B2_ARTICLE_GUIDELINES,
    B2_ESSAY_GUIDELINES,
    B2_FORMAL_LETTER_GUIDELINES,
    B2_INFORMAL_LETTER_GUIDELINES,
    B2_REVIEW_GUIDELINES,
    B2_STORY_GUIDELINES,
    get_b2_guidelines,
)
from app.graph.prompts.c1_advanced import (
    C1_ESSAY_GUIDELINES,
    C1_FORMAL_LETTER_GUIDELINES,
    C1_INFORMAL_LETTER_GUIDELINES,
    C1_PROPOSAL_GUIDELINES,
    C1_REPORT_GUIDELINES,
    C1_REVIEW_GUIDELINES,
    get_c1_guidelines,
)
from app.graph.prompts.templates import get_level_guidelines
from app.graph.nodes.writing_analysis import mock_analyze_writing
from app.graph.nodes.feedback_gen import generate_feedback_deterministic


def test_b2_first_prompts_resolution():
    assert get_b2_guidelines("essay") == B2_ESSAY_GUIDELINES
    assert get_b2_guidelines("review") == B2_REVIEW_GUIDELINES
    assert get_b2_guidelines("formal_letter") == B2_FORMAL_LETTER_GUIDELINES
    assert get_b2_guidelines("formal_email") == B2_FORMAL_LETTER_GUIDELINES
    assert get_b2_guidelines("informal_letter") == B2_INFORMAL_LETTER_GUIDELINES
    assert get_b2_guidelines("informal_email") == B2_INFORMAL_LETTER_GUIDELINES
    assert get_b2_guidelines("story") == B2_STORY_GUIDELINES
    assert get_b2_guidelines("article") == B2_ARTICLE_GUIDELINES

    # Check key departmental conditions in B2 Essay
    assert "MAX 4" in B2_ESSAY_GUIDELINES
    assert "[WW]" in B2_ESSAY_GUIDELINES
    assert "Zero tolerance for contractions" in B2_ESSAY_GUIDELINES
    assert "140–190" in B2_ESSAY_GUIDELINES


def test_c1_advanced_prompts_resolution():
    assert get_c1_guidelines("essay") == C1_ESSAY_GUIDELINES
    assert get_c1_guidelines("report") == C1_REPORT_GUIDELINES
    assert get_c1_guidelines("proposal") == C1_PROPOSAL_GUIDELINES
    assert get_c1_guidelines("review") == C1_REVIEW_GUIDELINES
    assert get_c1_guidelines("formal_letter") == C1_FORMAL_LETTER_GUIDELINES
    assert get_c1_guidelines("informal_letter") == C1_INFORMAL_LETTER_GUIDELINES

    # Check key departmental conditions in CAE Essay
    assert "THE FORMAL WALL" in C1_ESSAY_GUIDELINES
    assert "GOLDEN TICKET" in C1_ESSAY_GUIDELINES
    assert "MAX 4" in C1_ESSAY_GUIDELINES
    assert "220–260" in C1_ESSAY_GUIDELINES

    # Check key conditions in CAE Proposal
    assert "matter-of-fact Sub-headings" in C1_PROPOSAL_GUIDELINES
    assert "would benefit" in C1_PROPOSAL_GUIDELINES

    # Check key conditions in CAE Review
    assert "basis" in C1_REVIEW_GUIDELINES
    assert "Passive of Experience" in C1_REVIEW_GUIDELINES


def test_writing_analysis_departmental_codes():
    text = "People is thinking that I am agree with the technology and don't care about informations."
    mistakes, praise = mock_analyze_writing(text, level="B2")
    
    assert len(mistakes) >= 4
    codes = {m["code"] for m in mistakes if "code" in m}
    assert "[GR]" in codes or "GR" in codes
    assert "[WW]" in codes or "WW" in codes
    assert "[INF]" in codes or "INF" in codes
    assert len(praise) >= 1
    assert any("✓" in p for p in praise)


def test_sandwich_feedback_structure():
    rubric_dummy = {
        "raw_score": 14.0,
        "institutional_score": 7.0,
        "length_penalty": False,
        "word_count_status": "NORMAL",
    }
    feedback = generate_feedback_deterministic(
        level="C1",
        text_type="essay",
        word_count=235,
        rubric_eval=rubric_dummy,
        mistakes=[],
    )

    # Top Bread (Strengths)
    assert len(feedback["strengths"]) >= 2
    # The Filling (Areas for improvement)
    assert len(feedback["areas_for_improvement"]) >= 2
    # Bottom Bread (Actionable tips)
    assert len(feedback["actionable_tips"]) == 3
    # C1 Level-Up goal
    assert feedback["c1_level_up_goal"] is not None
    assert "Meta C1" in feedback["c1_level_up_goal"]
    # Checklist Audit
    assert "word_count" in feedback["checklist_audit"]
    # Suggested Rewrites
    assert len(feedback["suggested_rewrites"]) >= 2

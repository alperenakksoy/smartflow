"""Unit tests for Layer 4 — confidence gate (no LLM calls needed)."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from layers.layer4_gate import confidence_gate


def test_auto_process_high_confidence():
    result = confidence_gate(0.95, 0.95, 0.90)
    assert result["decision"] == "AUTO_PROCESS"
    assert result["combined_confidence"] >= 0.75


def test_human_review_medium_confidence():
    result = confidence_gate(0.70, 0.55, 0.40)
    assert result["decision"] == "HUMAN_REVIEW"


def test_unclassified_low_confidence():
    result = confidence_gate(0.30, 0.20, 0.10)
    assert result["decision"] == "UNCLASSIFIED"
    assert result["combined_confidence"] < 0.50


def test_high_priority_prevents_auto_process():
    result = confidence_gate(
        0.99, 0.99, 0.99,
        priority="HIGH",
        compliance_flags=["FDCPA_WORKPLACE_CONTACT"],
    )
    assert result["decision"] == "HUMAN_REVIEW"


def test_high_priority_human_review_stays():
    result = confidence_gate(
        0.70, 0.60, 0.50,
        priority="HIGH",
        compliance_flags=["LEGAL_THREAT_DETECTED"],
    )
    assert result["decision"] == "HUMAN_REVIEW"


def test_decision_reason_contains_key_info():
    result = confidence_gate(0.80, 0.70, 0.60)
    reason = result["decision_reason"]
    assert "combined=" in reason
    assert "prod=" in reason
    assert "issue=" in reason
    assert "ner=" in reason


def test_ner_weight_contributes_to_combined():
    result_no_ner  = confidence_gate(0.80, 0.60, 0.00)
    result_with_ner = confidence_gate(0.80, 0.60, 1.00)
    assert result_with_ner["combined_confidence"] > result_no_ner["combined_confidence"]


def test_combined_confidence_formula():
    from config import PRODUCT_WEIGHT, ISSUE_WEIGHT, NER_WEIGHT
    pc, ic, nc = 0.8, 0.6, 0.5
    expected = round(pc * PRODUCT_WEIGHT + ic * ISSUE_WEIGHT + nc * NER_WEIGHT, 4)
    result   = confidence_gate(pc, ic, nc)
    assert result["combined_confidence"] == expected


def test_strict_gating_limits():
    # 1. Low product confidence pushes to HUMAN_REVIEW even if combined is high (0.80*0.35 + 0.95*0.50 + 0.80*0.15 = 0.875)
    result = confidence_gate(0.80, 0.95, 0.80)
    assert result["combined_confidence"] >= 0.75
    assert result["decision"] == "HUMAN_REVIEW"

    # 2. Low issue confidence pushes to HUMAN_REVIEW (0.95*0.35 + 0.80*0.50 + 0.80*0.15 = 0.8525)
    result = confidence_gate(0.95, 0.80, 0.80)
    assert result["combined_confidence"] >= 0.75
    assert result["decision"] == "HUMAN_REVIEW"

    # 3. Low ner confidence pushes to HUMAN_REVIEW (0.95*0.35 + 0.95*0.50 + 0.40*0.15 = 0.8675)
    result = confidence_gate(0.95, 0.95, 0.40)
    assert result["combined_confidence"] >= 0.75
    assert result["decision"] == "HUMAN_REVIEW"


def test_template_dispute_detection():
    # Generic FCRA/15 USC 1681 dispute template
    narrative = (
        "There are collection accounts on my report that I believe contain inaccurate information. "
        "Under my rights pursuant to 15 USC 1681e ( b ) and 15 USC 1681i, I am entitled to an accurate credit report. "
        "I request a review of these entries, and if they can not be verified as accurate, I ask that they be removed."
    )
    result = confidence_gate(0.99, 0.99, 0.99, narrative=narrative)
    assert result["decision"] == "HUMAN_REVIEW"
    assert "GENERIC_TEMPLATE_DISPUTE" in result["decision_reason"]

    # Non-template complaint should remain AUTO_PROCESS if confidences are high
    narrative_real = "I had a Citibank card and they charged me {$100.00} fee which is wrong."
    result_real = confidence_gate(0.95, 0.95, 0.80, narrative=narrative_real)
    assert result_real["decision"] == "AUTO_PROCESS"


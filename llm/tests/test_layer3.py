"""Unit tests for Layer 3 — NER + compliance rules (no LLM calls needed)."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from layers.layer3_ner import DebtNER, apply_compliance_rules


def test_workplace_contact_sets_high_priority():
    ner    = DebtNER(workplace_contact=True)
    result = apply_compliance_rules(ner)
    assert result["priority"] == "HIGH"
    assert "FDCPA_WORKPLACE_CONTACT" in result["compliance_flags"]


def test_legal_threat_sets_high_priority():
    ner    = DebtNER(legal_threat=True)
    result = apply_compliance_rules(ner)
    assert result["priority"] == "HIGH"
    assert "LEGAL_THREAT_DETECTED" in result["compliance_flags"]


def test_already_paid_adds_validate_flag():
    ner    = DebtNER(debt_status="already_paid")
    result = apply_compliance_rules(ner)
    assert result["priority"] == "STANDARD"
    assert "VALIDATE_PAYMENT_RECORDS" in result["compliance_flags"]


def test_dispute_raised_adds_flag():
    ner    = DebtNER(dispute_raised=True)
    result = apply_compliance_rules(ner)
    assert "DISPUTE_RIGHTS_APPLICABLE" in result["compliance_flags"]


def test_clean_record_no_flags():
    ner    = DebtNER(workplace_contact=False, legal_threat=False,
                     debt_status="unknown", dispute_raised=False)
    result = apply_compliance_rules(ner)
    assert result["priority"] == "STANDARD"
    assert result["compliance_flags"] == []


def test_both_high_priority_triggers():
    ner    = DebtNER(workplace_contact=True, legal_threat=True)
    result = apply_compliance_rules(ner)
    assert result["priority"] == "HIGH"
    assert len(result["compliance_flags"]) == 2


def test_ner_model_defaults():
    ner = DebtNER()
    assert ner.amount is None
    assert ner.debt_status is None
    assert ner.workplace_contact is None
    assert ner.dispute_raised is None
    assert ner.communication_channel is None

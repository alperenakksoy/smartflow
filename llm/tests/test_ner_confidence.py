import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from layers.layer3_ner import DebtNER, _score_ner_quality, _FALLBACK


def test_full_extraction_capped():
    ner = DebtNER(
        amount="$500", debt_status="already_paid",
        workplace_contact=True, legal_threat=False,
        dates=["2024-01-01"], creditor_name="ABC Corp",
        dispute_raised=True, communication_channel="phone",
    )
    assert _score_ner_quality(ner) == 0.95


def test_empty_extraction_floored():
    ner = DebtNER()
    assert _score_ner_quality(ner) == 0.35


def test_fallback_entity_floored():
    # _FALLBACK has booleans set to False (not None) → workplace/legal/dispute each +0.10
    # raw = 0.30 → floored to 0.35
    assert _score_ner_quality(_FALLBACK) == 0.35


def test_partial_extraction():
    ner = DebtNER(amount="$200", creditor_name="XYZ Debt")
    # 0.15 + 0.15 = 0.30 → floored to 0.35
    assert _score_ner_quality(ner) == 0.35


def test_medium_extraction():
    ner = DebtNER(
        creditor_name="ABC Collections",
        debt_status="not_paid",
        workplace_contact=True,
        communication_channel="phone",
    )
    # 0.15 + 0.15 + 0.10 + 0.10 = 0.50
    assert _score_ner_quality(ner) == 0.50

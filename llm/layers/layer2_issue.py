"""
layers/layer2_issue.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Issue classification — selects the specific CFPB issue category for a complaint.

Classification strategy (Sprint 9)
-------------------------------------
Credit card  → flat selection over all 30 categories (single LLM call)
              Sprint 9 diagnosis: CC confusion is spread across many rare
              categories; hierarchical grouping is lower priority.

Debt collection → 2-stage hierarchical selection (two LLM calls)
              Stage 1: LLM picks one of 3 FDCPA-derived broad groups
                         DEBT_VALIDITY | COMMUNICATION_CONDUCT | LEGAL_ACTION
              Stage 2: LLM picks the specific issue within that group (3-5 choices)
              Rationale: 11-way selection among semantically similar categories
              causes systematic confusion. Reducing to 3-way then 3-5-way
              selection matches the regulatory structure (FDCPA §§804-810)
              and makes each decision independently tractable.

Architecture rationale
----------------------
* Groups are derived from FDCPA regulatory sections, NOT from observed failures.
  This keeps the solution principled and transferable to other FDCPA datasets.
* Fuzzy matching applied at stage 2 output — handles minor formatting deviations.
* first_token_confidence used for each stage independently; combined as min().
* All issue lists and their prompt sections are built once at import time.

Sprint history
--------------
Sprint 3  Semantic similarity (all-MiniLM-L6-v2) added; cosine = confidence.
Sprint 5  confidence = first_token_confidence; verification prompt removed.
Sprint 7  Pre-filter removed (recall@k showed it hurts DC recall).
Sprint 8  Descriptions added to prompt → issue accuracy 20-27% → 36.7%.
Sprint 9  Hierarchical 2-stage for DC; flat with full descriptions for CC.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from rapidfuzz import process, fuzz
from sentence_transformers import SentenceTransformer

from config import (
    DATASETS_DIR,
    ISSUE_FUZZY_THRESHOLD,
    SENTENCE_MODEL,
    USE_HIERARCHICAL_DC,
)
from utils.ollama_client import get_llm
from utils.metrics import first_token_confidence
from utils.prompts import (
    LAYER2_SELECTION_PROMPT,
    LAYER2_HIERARCHICAL_STAGE1_PROMPT,
    LAYER2_HIERARCHICAL_STAGE2_PROMPT,
)
from utils.issue_descriptions import (
    CREDIT_CARD_TAXONOMY,
    DEBT_COLLECTION_TAXONOMY,
    CREDIT_CARD_DESCRIPTIONS,
    DEBT_COLLECTION_DESCRIPTIONS,
)

# ── Load canonical issue lists from dataset ──────────────────────────────────
_df = pd.read_csv(DATASETS_DIR / "group_A.csv")
CREDIT_CARD_ISSUES     = _df[_df["Product"] == "Credit card"]["Issue"].unique().tolist()
DEBT_COLLECTION_ISSUES = _df[_df["Product"] == "Debt collection"]["Issue"].unique().tolist()

# ── Pre-embed issue labels for fuzzy matching (loaded once at import) ─────────
_embedder = SentenceTransformer(SENTENCE_MODEL)

# ── Build prompt sections once at import (no per-call overhead) ───────────────

# Credit card — flat: descriptions + distinguishing notes, no examples
_cc_issue_list_str = CREDIT_CARD_TAXONOMY.flat_prompt_section(
    CREDIT_CARD_ISSUES,
    include_examples=False,        # CC uses flat mode
    include_distinguishing=True,
)

# Debt collection — flat (Sprint 10: include_examples=True for the 3 critical categories)
_dc_issue_list_str_flat = DEBT_COLLECTION_TAXONOMY.flat_prompt_section(
    DEBT_COLLECTION_ISSUES,
    include_examples=True,
    include_distinguishing=True,
)

# Debt collection — hierarchical stage 1: group descriptions
_dc_group_list_str = DEBT_COLLECTION_TAXONOMY.group_prompt_section()

# Debt collection — hierarchical stage 2: per-group issue lists (keyed by group name)
_dc_stage2_lists: dict[str, str] = {
    group_name: DEBT_COLLECTION_TAXONOMY.flat_prompt_section(
        DEBT_COLLECTION_TAXONOMY.group_categories(group_name),
        include_examples=False,
        include_distinguishing=True,
    )
    for group_name in DEBT_COLLECTION_TAXONOMY.group_names
}


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fuzzy_match(text: str, candidates: list[str]) -> str:
    """Return the best fuzzy match from candidates, or candidates[0] if below threshold."""
    result = process.extractOne(text, candidates, scorer=fuzz.token_sort_ratio)
    if result and result[1] >= ISSUE_FUZZY_THRESHOLD:
        return result[0]
    return candidates[0]


def _best_group_match(llm_output: str) -> str | None:
    """Return the group name that best matches the LLM's stage-1 output.

    Tries exact match first, then case-insensitive, then token overlap.
    Returns None if no match found (triggers flat fallback).
    """
    clean = llm_output.strip().upper()
    group_names = DEBT_COLLECTION_TAXONOMY.group_names

    # Exact (case-insensitive)
    for name in group_names:
        if name.upper() == clean:
            return name

    # Substring — LLM may output a word from the group name
    for name in group_names:
        if name.upper() in clean or clean in name.upper():
            return name

    # Token overlap — partial match
    clean_tokens = set(clean.split("_"))
    best, best_score = None, 0
    for name in group_names:
        tokens = set(name.split("_"))
        score  = len(clean_tokens & tokens)
        if score > best_score:
            best, best_score = name, score

    return best if best_score > 0 else None


# ─────────────────────────────────────────────────────────────────────────────
# Classification functions
# ─────────────────────────────────────────────────────────────────────────────

def _classify_flat(
    complaint_text: str,
    allowed_issues: list[str],
    issue_list_str: str,
    temperature: float = None,
) -> tuple[str, float]:
    """Single-stage LLM selection over the full issue list."""
    prompt   = LAYER2_SELECTION_PROMPT.format(
        complaint_text=complaint_text,
        issue_list=issue_list_str,
    )
    response = get_llm(temperature=temperature).invoke(prompt)
    output   = response.content.strip()
    issue    = _fuzzy_match(output, allowed_issues)
    conf     = first_token_confidence(response)
    return issue, conf


def _classify_hierarchical_dc(
    complaint_text: str,
    temperature: float = None,
) -> tuple[str, float]:
    """2-stage hierarchical classification for debt collection issues.

    Stage 1: LLM selects one of 3 FDCPA-derived broad groups.
    Stage 2: LLM selects the specific issue within that group.

    If stage-1 output cannot be resolved to a valid group (unexpected LLM
    output), falls back gracefully to flat classification over all 11 issues.
    """
    llm = get_llm(temperature=temperature)

    # ── Stage 1: group selection ─────────────────────────────────────────────
    s1_prompt  = LAYER2_HIERARCHICAL_STAGE1_PROMPT.format(
        complaint_text=complaint_text,
        group_list=_dc_group_list_str,
    )
    s1_response = llm.invoke(s1_prompt)
    s1_output   = s1_response.content.strip()
    s1_conf     = first_token_confidence(s1_response)

    selected_group = _best_group_match(s1_output)

    if selected_group is None:
        # Graceful fallback: flat classification over all DC issues
        return _classify_flat(
            complaint_text, DEBT_COLLECTION_ISSUES, _dc_issue_list_str_flat, temperature=temperature
        )

    # ── Stage 2: issue selection within the selected group ───────────────────
    group_issues   = DEBT_COLLECTION_TAXONOMY.group_categories(selected_group)
    s2_issue_list  = _dc_stage2_lists[selected_group]

    s2_prompt  = LAYER2_HIERARCHICAL_STAGE2_PROMPT.format(
        complaint_text=complaint_text,
        selected_group=selected_group,
        issue_list=s2_issue_list,
    )
    s2_response = llm.invoke(s2_prompt)
    s2_output   = s2_response.content.strip()
    s2_conf     = first_token_confidence(s2_response)

    issue = _fuzzy_match(s2_output, group_issues)

    # Combined confidence = min of both stages (conservative; both must be right)
    combined_conf = round(min(s1_conf, s2_conf), 4)

    return issue, combined_conf


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def classify_issue(complaint_text: str, product: str) -> tuple[str, float]:
    """Classify the issue category for a complaint.

    Dispatches to flat or hierarchical classification based on product and
    the USE_HIERARCHICAL_DC config flag. Runs a single deterministic prediction
    at temperature=0 to maximize classification speed and stability.
    """
    if product not in ("Credit card", "Debt collection"):
        return "Unknown Issue", 0.0

    if product == "Credit card":
        issue, conf = _classify_flat(
            complaint_text, CREDIT_CARD_ISSUES, _cc_issue_list_str, temperature=0.0
        )
    else:  # Debt collection
        if USE_HIERARCHICAL_DC:
            issue, conf = _classify_hierarchical_dc(complaint_text, temperature=0.0)
        else:
            issue, conf = _classify_flat(
                complaint_text, DEBT_COLLECTION_ISSUES, _dc_issue_list_str_flat, temperature=0.0
            )

    return issue, conf

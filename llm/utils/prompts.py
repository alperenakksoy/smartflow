# ─────────────────────────────────────────────
# Layer 1 — Product classification
# ─────────────────────────────────────────────

# Zero-shot fallback (kept for reference / ablation studies)
LAYER1_ZERO_SHOT_PROMPT = """\
You are a precise customer service classification bot.
Classify the following customer complaint into exactly one of these two categories. Do not include any other text.

Categories:
- Credit card
- Debt collection

Complaint: {complaint_text}
Category:"""

# Guided prompt — includes explicit guidelines to distinguish between categories,
# specifically anchoring credit report disputes involving collection accounts to Debt collection.
LAYER1_GUIDED_PROMPT = """\
You are a precise customer service classification bot.
Classify the following customer complaint into exactly one of these two categories. Respond with ONLY the category name.

Categories:
- Credit card
- Debt collection

Classification Guidelines:
1. Use 'Debt collection' if the complaint involves:
   - A collection agency, debt collector, or creditor attempting to collect a past-due debt or charge-off.
   - Disputing a collection account, charge-off, or trying to remove collection entries/records from a credit report (FCRA disputes regarding debt collection).
   - Debt validity issues, payment status of collections, accounts past the statute of limitations, or collector harassment.
   - Harassment, excessive calling, or collection calls (e.g. repeated missed calls, daily phone calls, calling neighbors/family) from any company or bank (including credit card issuers like Barclays, Chase, Citi) concerning an unpaid or past-due account.
   - Unpaid utility, medical, telecom/phone carrier (e.g. Verizon, AT&T, T-Mobile), or other service bills that have been sent to collections or are being collected.
2. Use 'Credit card' if the complaint involves:
   - A bank credit card account (e.g. Capital One, US Bank Credit Card, American Express card).
   - Billing statement disputes, credit card late fees, APR/interest rates, credit card rewards, or transactions.
   - Fraudulent transactions or chargeback requests directly on a credit card.
   - Note: If the dispute is about a bank's credit card account but focuses on internal collections, charge-offs, harassment/calling tactics for unpaid balances, or debts past the statute of limitations, prioritize 'Debt collection' if it centers on the collection/credit reporting of the unpaid debt rather than a billing/transaction error.
3. If the complaint explicitly mentions a third-party collection agency, debt buyer, or collector (e.g., Portfolio Recovery Associates, LVNV Funding, Midland Funding, Southwest Credit Systems, Caine & Weiner, Transworld Systems, Access Receivables, etc.) or uses terms like "collection account", "sent to collections", "debt collector", "collections", the category is ALWAYS 'Debt collection', even if the underlying debt originated from a credit card account.

Complaint: {complaint_text}
Category:"""

# Few-shot prompt — examples chosen to cover edge cases and ambiguous phrasing.
# NOTE: confidence is measured via verification prompt, NOT first-token logprob,
# because few-shot changes the token distribution and breaks logprob calibration.
LAYER1_FEW_SHOT_PROMPT = """\
You are a precise financial complaint classification bot.
Classify the complaint into exactly one of these two categories. Respond with ONLY the category name.

Categories:
- Credit card
- Debt collection

Examples:
Complaint: My Citibank credit card shows a charge I did not make and they refused to reverse it.
Category: Credit card

Complaint: A debt collector keeps calling me about a balance I already paid off two years ago.
Category: Debt collection

Complaint: I was charged a late fee on my Visa even though my payment posted on time.
Category: Credit card

Complaint: A collection agency sent me a letter about a medical debt I have never heard of.
Category: Debt collection

Complaint: {complaint_text}
Category:"""

# Verification prompt — used instead of logprob for confidence under few-shot.
LAYER1_VERIFICATION_PROMPT = """\
You are an auditor verifying financial complaint classifications.

Valid categories:
- Credit card
- Debt collection

Complaint: {complaint_text}
Assigned Category: {predicted_product}

Is "{predicted_product}" the correct category for this complaint?
Respond with exactly one word: Yes or No.

Correct?"""


# ─────────────────────────────────────────────
# Layer 2 — Issue classification
# ─────────────────────────────────────────────

# Sprint 8: issue list now includes per-label descriptions.
# Sprint 9: list may also include examples + distinguishing notes for confounded categories.
LAYER2_SELECTION_PROMPT = """\
You are a precise financial complaint routing engine.

Available issue categories (each has a description; some have distinguishing notes and examples):
{issue_list}

Read the descriptions and examples carefully to distinguish between similar-sounding categories.

Complaint: {complaint_text}

Respond with the EXACT issue name (the part before the first colon) and nothing else.

Issue:"""

LAYER2_VERIFICATION_PROMPT = """\
You are an auditor verifying complaint classifications.

Complaint: {complaint_text}
Assigned Category: {predicted_issue}

Is this assigned category a correct match for the complaint?
Respond with exactly one word: Yes or No.

Correct?"""


# ─────────────────────────────────────────────────────────────────────────────
# Layer 2 — Hierarchical prompts (Sprint 9)
# Stage 1: select the broad group; Stage 2: select the specific issue within group.
# ─────────────────────────────────────────────────────────────────────────────

LAYER2_HIERARCHICAL_STAGE1_PROMPT = """\
You are a precise financial complaint routing engine performing a two-step classification.

Complaint: {complaint_text}

Step 1 of 2: Identify which BROAD GROUP best describes this complaint.

Available groups:
{group_list}

Respond with the EXACT group name (e.g. DEBT_VALIDITY) and nothing else.

Group:"""

LAYER2_HIERARCHICAL_STAGE2_PROMPT = """\
You are a precise financial complaint routing engine performing a two-step classification.

Complaint: {complaint_text}

You have already determined this complaint belongs to the group: {selected_group}

Step 2 of 2: Now select the SPECIFIC issue category within that group.

Available categories in this group:
{issue_list}

Read the descriptions and examples carefully to make the most precise selection.
Respond with the EXACT issue name (the part before the first colon) and nothing else.

Issue:"""




# ─────────────────────────────────────────────
# Layer 3 — NER + entity extraction
# ─────────────────────────────────────────────

LAYER3_EXTRACTION_PROMPT = """\
Extract financial complaint entities step by step.

Step 1 - Dollar amount: Look for patterns like $X or "X dollars". What amount is mentioned?
Step 2 - Payment status: Has the consumer already paid this debt? (already_paid / not_paid / unknown)
Step 3 - Workplace contact: Was the consumer contacted at their workplace? (true / false)
Step 4 - Legal threat: Did the collector or collection agency threaten the consumer with legal action, lawsuits, or arrest? Respond with true only if the collector made the threat. If the consumer is the one threatening to sue the collector, or if it is just a general reference to legal actions, respond with false. (true / false)
Step 5 - Dates: What dates are explicitly mentioned?
Step 6 - Creditor name: What is the name of the creditor or collection agency?
Step 7 - Dispute raised: Did the consumer raise a dispute about the debt's validity? (true / false)
Step 8 - Contact method: How was the consumer contacted? (phone / mail / in_person / unknown)

Complaint: {narrative}"""

LAYER3_VERIFICATION_PROMPT = """\
You are an auditor verifying entity extraction from a financial complaint.

Complaint: {narrative}
Extracted entities:
- Amount: {amount}
- Debt status: {debt_status}
- Workplace contact: {workplace_contact}
- Legal threat: {legal_threat}
- Dates: {dates}
- Creditor name: {creditor_name}
- Dispute raised: {dispute_raised}
- Contact channel: {communication_channel}

Are these entities correctly and completely extracted from the complaint?
Respond with exactly one word: Yes or No.

Correct?"""

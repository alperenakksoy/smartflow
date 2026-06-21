from keywords.credit_card_workflow import run_credit_card_workflow

result = run_credit_card_workflow(
    complaint_id="COMP_001",
    product="Credit card",
    issue="Unauthorized transaction",
    narrative="Customer says this transaction was unauthorized and not made by them.",
    confidence=0.92
)

print(result)
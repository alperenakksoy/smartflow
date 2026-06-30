from utils.ollama_client import get_llm
from utils.metrics import first_token_confidence
from utils.prompts import LAYER1_GUIDED_PROMPT


def is_ambiguous_short_complaint(text: str) -> bool:
    """Detect if the complaint narrative is short and lacks clear product indicator keywords."""
    if not text or len(text) >= 150:
        return False
    
    t = text.lower()
    
    # Strong Credit Card keywords
    cc_keywords = [
        "card", "visa", "mastercard", "amex", "discover", "express", "credit limit",
        "billing", "statement", "apr", "interest", "rewards", "points", "purchase",
        "transaction", "merchant", "chargeback", "bank", "annual fee", "late fee"
    ]
    
    # Strong Debt Collection keywords
    dc_keywords = [
        "debt", "collection", "collector", "agency", "portfolio", "lvnv", "midland",
        "verify", "validation", "validate", "bureau", "credit report", "credit file",
        "garnish", "garnishment", "owe", "owed", "creditor", "carrier", "verizon",
        "t-mobile", "at&t", "sprint", "phone bill", "medical bill"
    ]
    
    # If any keyword is found, it is not ambiguous
    if any(k in t for k in cc_keywords) or any(k in t for k in dc_keywords):
        return False
        
    return True


def classify_product(complaint_text: str) -> tuple[str, float]:
    llm      = get_llm()
    prompt   = LAYER1_GUIDED_PROMPT.format(complaint_text=complaint_text)
    response = llm.invoke(prompt)
    prediction = response.content.strip()

    if "credit card" in prediction.lower():
        prediction = "Credit card"
    elif "debt collection" in prediction.lower():
        prediction = "Debt collection"

    conf = first_token_confidence(response)
    
    # Dampen confidence if the complaint is short and lacks product-specific keywords
    if is_ambiguous_short_complaint(complaint_text):
        conf = round(conf * 0.75, 4)

    # First-token logprob = model's posterior P(category | complaint).
    # Binary classification: P("Credit") or P("Debt") as first generated token.
    # Zero-shot baseline confirmed well-calibrated: conf≈0.81, acc≈0.80.
    return prediction, conf


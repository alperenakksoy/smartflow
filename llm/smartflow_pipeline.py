import pandas as pd
from layers.layer1_product import classify_product
from layers.layer2_issue import classify_issue
from layers.layer3_ner import extract_entities, apply_compliance_rules
from layers.layer4_gate import confidence_gate


def run_pipeline(narrative: str, fallback_product: str = None, fallback_issue: str = None) -> dict:
    if not narrative or str(narrative).strip() == "":
        gate = confidence_gate(0.5, 0.5, 0.0, "STANDARD", ["NO_NARRATIVE"])
        return {
            "product":               fallback_product or "Unknown",
            "product_confidence":    0.5,
            "issue":                 fallback_issue or "Unknown",
            "issue_confidence":      0.5,
            "amount":                None,
            "debt_status":           "unknown",
            "workplace_contact":     False,
            "legal_threat":          False,
            "creditor_name":         None,
            "dispute_raised":        False,
            "communication_channel": "unknown",
            "ner_confidence":        0.0,
            "priority":              "STANDARD",
            "compliance_flags":      ["NO_NARRATIVE"],
            "combined_confidence":   gate["combined_confidence"],
            "decision":              "HUMAN_REVIEW",
            "decision_reason":       gate["decision_reason"],
        }

    product,  product_conf = classify_product(narrative)
    issue,    issue_conf   = classify_issue(narrative, product)
    ner,      ner_conf     = extract_entities(narrative)
    routing                = apply_compliance_rules(ner)
    gate                   = confidence_gate(
        product_conf, issue_conf, ner_conf,
        routing["priority"], routing["compliance_flags"],
        narrative=narrative,
    )

    return {
        "product":               product,
        "product_confidence":    product_conf,
        "issue":                 issue,
        "issue_confidence":      issue_conf,
        "amount":                ner.amount,
        "debt_status":           ner.debt_status,
        "workplace_contact":     ner.workplace_contact,
        "legal_threat":          ner.legal_threat,
        "creditor_name":         ner.creditor_name,
        "dispute_raised":        ner.dispute_raised,
        "communication_channel": ner.communication_channel,
        "ner_confidence":        ner_conf,
        "priority":              routing["priority"],
        "compliance_flags":      routing["compliance_flags"],
        "combined_confidence":   gate["combined_confidence"],
        "decision":              gate["decision"],
        "decision_reason":       gate["decision_reason"],
    }


if __name__ == "__main__":
    import time
    df     = pd.read_csv("datasets/group_A.csv")
    sample = df[["Product", "Issue", "Consumer complaint narrative"]].dropna().head(5)

    for _, row in sample.iterrows():
        start     = time.time()
        narrative = row["Consumer complaint narrative"]
        print("=" * 70)
        print(f"NARRATIVE    : {narrative[:65]}...")
        print(f"GROUND TRUTH : {row['Product']} | {row['Issue']}")

        result = run_pipeline(narrative)

        print(f"LLM PRODUCT  : {result['product']} ({result['product_confidence']})")
        print(f"LLM ISSUE    : {result['issue']} ({result['issue_confidence']})")
        print(f"CREDITOR     : {result['creditor_name']}")
        print(f"NER CONF     : {result['ner_confidence']}")
        print(f"PRIORITY     : {result['priority']}")
        print(f"FLAGS        : {result['compliance_flags']}")
        print(f"DECISION     : {result['decision']} ({result['combined_confidence']})")
        print(f"REASON       : {result['decision_reason']}")
        print(f"TIME         : {time.time()-start:.1f}s")
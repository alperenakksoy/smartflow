import os
import json

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
JSON_PATH = os.path.join(PROJECT_ROOT, "data", "llm_input.json")


def load_complaint_from_json(json_path=None):
    path = json_path or JSON_PATH

    if not os.path.exists(path):
        print(f"[JSON Loader] File not found: {path}")
        return None

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    llm_output = data.get("llm_output", {})
    product = (llm_output.get("product") or "").strip()

    if product.lower() != "credit card":
        print(f"[JSON Loader] Not a credit card complaint (product='{product}').")
        return None

    complaint_id = data.get("complaint_id", "JSON-001")

    return {
        "complaint_id":   complaint_id,
        "consumer_id":    f"CUST_{complaint_id}",
        "narrative":      data.get("narrative", ""),
        "complaint_type": llm_output.get("issue", ""),
        "product":        product,
        "llm_output":     llm_output,
        "source":         "json_file",
    }


if __name__ == "__main__":
    c = load_complaint_from_json()
    if c:
        print(f"Loaded: {c['complaint_id']} - {c['complaint_type']}")
        print(f"Narrative: {c['narrative'][:70]}...")
    else:
        print("No complaint loaded.")
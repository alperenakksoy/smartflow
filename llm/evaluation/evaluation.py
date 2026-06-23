"""
Evaluation pipeline for SmartFlow.

Run from project root:
    python evaluation/evaluation.py          # default 30 samples
    python evaluation/evaluation.py --n 5   # quick dev run
    python evaluation/evaluation.py --n 5 --groups A   # single group
"""

import os
import sys
import argparse
import time
from collections import Counter
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz

sys.path.insert(0, str(Path(__file__).parent.parent))

from smartflow_pipeline import run_pipeline
from config import DEFAULT_SAMPLE_SIZE, DEV_SAMPLE_SIZE, RESULTS_DIR, DATASETS_DIR

PROMPT_TYPE = "few_shot_fuzzy"

# ── Console formatting ───────────────────────────────────────────────
# Enable ANSI + UTF-8 so colours and box characters render on Windows.
os.system("")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

_COLOR = sys.stdout.isatty() or bool(os.environ.get("FORCE_COLOR"))


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


GREEN, RED, YELLOW, CYAN, DIM, BOLD = "32", "31", "33", "36", "2", "1"

TICK = lambda ok: _c("✓", GREEN) if ok else _c("✗", RED)


def _decision_tag(decision: str) -> str:
    code = {"AUTO_PROCESS": GREEN, "HUMAN_REVIEW": YELLOW, "UNCLASSIFIED": RED}.get(decision, DIM)
    return _c(f"{decision:<13}", code)


def _bar(frac: float, width: int = 22) -> str:
    filled = int(round(frac * width))
    code = GREEN if frac >= 0.75 else (YELLOW if frac >= 0.50 else RED)
    return _c("█" * filled, code) + _c("·" * (width - filled), DIM)


def _rule(char: str = "─", width: int = 78) -> str:
    return _c(char * width, DIM)


def normalize_product(s: str) -> str:
    s = str(s).strip().lower()
    if "credit" in s:
        return "Credit card"
    if "debt" in s:
        return "Debt collection"
    return "Other"


def issue_match_fuzzy(true_issue: str, pred_issue: str, threshold: int = 85) -> bool:
    score = fuzz.token_sort_ratio(str(true_issue).strip(), str(pred_issue).strip())
    return score >= threshold


def run_group(group: str, sample_size: int = DEFAULT_SAMPLE_SIZE, shuffle: bool = False, seed: int = None) -> dict:
    seed_note = f" · seed={seed}" if shuffle else ""
    print()
    print(_rule("━"))
    print(_c(f"  GROUP {group}", BOLD) + _c(f"   {PROMPT_TYPE} · n={sample_size}{seed_note}", DIM))
    print(_rule("━"))
    print(_c(f"  {'#':>3}  {'Prod':^5} {'Issue':^6}  {'Decision':<13}  {'P':>4} {'I':>4} {'NER':>4}  {'time':>5}", DIM))
    print(_rule())

    df = pd.read_csv(DATASETS_DIR / f"group_{group}.csv")

    cols = ["Product", "Issue", "Consumer complaint narrative"]
    if group == "C":
        cols.append("original_issue")

    df_valid = df[cols].dropna(subset=["Consumer complaint narrative"])
    if shuffle:
        sample = df_valid.sample(n=min(sample_size, len(df_valid)), random_state=seed)
    else:
        sample = df_valid.head(sample_size)

    prod_true, prod_pred = [], []
    issue_true, issue_pred = [], []
    decisions  = []
    prod_confs, issue_confs, ner_confs = [], [], []
    detailed_rows = []
    errors = []

    for i, (_, row) in enumerate(sample.iterrows()):
        start     = time.time()
        narrative = str(row["Consumer complaint narrative"])
        result    = run_pipeline(narrative)

        true_prod = normalize_product(row["Product"])
        pred_prod = normalize_product(result["product"])
        prod_true.append(true_prod)
        prod_pred.append(pred_prod)

        true_iss = row["original_issue"] if group == "C" else row["Issue"]
        issue_true.append(str(true_iss).strip())
        issue_pred.append(str(result["issue"]).strip())

        decisions.append(result["decision"])
        prod_confs.append(result["product_confidence"])
        issue_confs.append(result["issue_confidence"])
        ner_confs.append(result["ner_confidence"])

        prod_ok  = "OK" if true_prod == pred_prod else "XX"
        issue_exact = str(true_iss).strip() == str(result["issue"]).strip()
        issue_fuzzy = issue_match_fuzzy(str(true_iss), str(result["issue"]))
        issue_ok = "OK" if issue_exact else ("~?" if issue_fuzzy else "XX")

        detailed_rows.append({
            "group":               group,
            "sample_idx":          i,
            "true_product":        true_prod,
            "pred_product":        pred_prod,
            "true_issue":          str(true_iss).strip(),
            "pred_issue":          str(result["issue"]).strip(),
            "combined_confidence": result["combined_confidence"],
            "product_confidence":  result["product_confidence"],
            "issue_confidence":    result["issue_confidence"],
            "ner_confidence":      result["ner_confidence"],
            "product_correct":     int(true_prod == pred_prod),
            "issue_exact":         int(issue_exact),
            "issue_fuzzy_match":   int(issue_fuzzy),
            "decision":            result["decision"],
        })

        if true_prod != pred_prod or not issue_exact:
            errors.append({
                "idx": i + 1,
                "true_prod": true_prod,
                "pred_prod": pred_prod,
                "true_issue": str(true_iss).strip(),
                "pred_issue": str(result["issue"]).strip(),
                "decision": result["decision"],
            })

        print(
            f"  {i+1:>3}  "
            f"{TICK(prod_ok == 'OK'):^5} {TICK(issue_ok == 'OK'):^6}  "
            f"{_decision_tag(result['decision'])}  "
            f"{result['product_confidence']:>4.2f} {result['issue_confidence']:>4.2f} {result['ner_confidence']:>4.2f}  "
            f"{_c(f'{time.time()-start:>4.1f}s', DIM)}"
        )

    actual_n = len(prod_true)
    if actual_n == 0:
        print(f"ERROR: No valid samples for group {group} (all narratives empty). Skipping.")
        return {}
    if actual_n < sample_size:
        print(_c(f"  ! only {actual_n}/{sample_size} valid samples (empty narratives skipped)", YELLOW))

    # ── Metrics ──────────────────────────────────────────────────────
    prod_correct        = sum(t == p for t, p in zip(prod_true, prod_pred))
    issue_exact_correct = sum(t == p for t, p in zip(issue_true, issue_pred))
    issue_fuzzy_correct = sum(issue_match_fuzzy(t, p) for t, p in zip(issue_true, issue_pred))
    dec_counts          = Counter(decisions)

    def _scoreline(label, correct):
        frac = correct / actual_n
        return (f"  {label:<16} {_bar(frac)}  "
                f"{correct:>2}/{actual_n}  {_c(f'{frac*100:>5.1f}%', BOLD)}")

    print()
    print(_rule("━"))
    print(_c(f"  GROUP {group} · RESULTS", BOLD))
    print(_rule())
    print(_scoreline("Product acc",  prod_correct))
    print(_scoreline("Issue acc",    issue_exact_correct))
    if issue_fuzzy_correct != issue_exact_correct:
        print(_scoreline("Issue acc fuzzy", issue_fuzzy_correct))
    print(_rule())

    # decisions + confidence side notes
    parts = []
    for dec, code in (("AUTO_PROCESS", GREEN), ("HUMAN_REVIEW", YELLOW), ("UNCLASSIFIED", RED)):
        cnt = dec_counts.get(dec, 0)
        if cnt:
            parts.append(_c(f"{dec.split('_')[0].title()} {cnt} ({cnt/actual_n*100:.0f}%)", code))
    print("  Decisions   " + _c("·", DIM).join(f" {p} " for p in parts))
    print(f"  Avg conf    "
          f" P {sum(prod_confs)/actual_n:.2f} {_c('·', DIM)}"
          f" I {sum(issue_confs)/actual_n:.2f} {_c('·', DIM)}"
          f" NER {sum(ner_confs)/actual_n:.2f}")

    # ── Mismatches (compact) ─────────────────────────────────────────
    if errors:
        print(_rule())
        print(_c(f"  MISMATCHES ({len(errors)})", BOLD))
        for err in errors:
            if err["true_prod"] != err["pred_prod"]:
                detail = (_c("product", RED) + "  "
                          + f"{err['true_prod']} {_c('→', DIM)} {err['pred_prod']}")
            else:
                detail = (_c("issue  ", YELLOW) + "  "
                          + f"{err['true_issue'][:34]:<34} {_c('→', DIM)} {err['pred_issue'][:34]}")
            print(f"  {err['idx']:>3}  {detail}")
    else:
        print(_rule())
        print(_c("  ✓ no mismatches", GREEN))
    print(_rule("━"))

    # ── Per-row detailed CSV ─────────────────────────────────────────
    RESULTS_DIR.mkdir(exist_ok=True)
    detail_path = RESULTS_DIR / f"detailed_{group}.csv"
    pd.DataFrame(detailed_rows).to_csv(detail_path, index=False)
    print(f"\nDetailed rows saved: {detail_path}")

    return {
        "prompt_type":        PROMPT_TYPE,
        "group":              group,
        "product_acc":        f"{prod_correct/actual_n*100:.1f}%",
        "issue_acc_exact":    f"{issue_exact_correct/actual_n*100:.1f}%",
        "issue_acc_fuzzy":    f"{issue_fuzzy_correct/actual_n*100:.1f}%",
        "avg_prod_conf":      f"{sum(prod_confs)/actual_n:.3f}",
        "avg_issue_conf":     f"{sum(issue_confs)/actual_n:.3f}",
        "avg_ner_conf":       f"{sum(ner_confs)/actual_n:.3f}",
        "auto_process":       f"{dec_counts.get('AUTO_PROCESS', 0)/actual_n*100:.0f}%",
        "human_review":       f"{dec_counts.get('HUMAN_REVIEW', 0)/actual_n*100:.0f}%",
        "unclassified":       f"{dec_counts.get('UNCLASSIFIED', 0)/actual_n*100:.0f}%",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--n",      type=int, default=DEFAULT_SAMPLE_SIZE,
                        help=f"samples per group (default {DEFAULT_SAMPLE_SIZE}, dev={DEV_SAMPLE_SIZE})")
    parser.add_argument("--groups", type=str, default="A,C",
                        help="comma-separated groups to evaluate (default: A,C)")
    parser.add_argument("--shuffle", action="store_true",
                        help="shuffle dataset randomly before evaluating")
    parser.add_argument("--seed",    type=int, default=None,
                        help="random seed for shuffling")
    args = parser.parse_args()

    groups      = [g.strip().upper() for g in args.groups.split(",")]
    sample_size = args.n

    RESULTS_DIR.mkdir(exist_ok=True)
    all_results = [run_group(g, sample_size, shuffle=args.shuffle, seed=args.seed) for g in groups]

    print()
    print(_rule("━"))
    print(_c(f"  SUMMARY · {PROMPT_TYPE} · n={sample_size}", BOLD))
    print(_rule())
    print(_c(f"  {'Group':<6} {'Product':>9} {'Issue':>9} {'Auto':>7} {'Review':>8}", DIM))
    for r in all_results:
        if not r:
            continue
        print(f"  {r['group']:<6} {r['product_acc']:>9} {r['issue_acc_exact']:>9} "
              f"{r['auto_process']:>7} {r['human_review']:>8}")
    print(_rule("━"))
    results_df = pd.DataFrame(all_results)

    suffix   = f"_n{sample_size}" if sample_size != DEFAULT_SAMPLE_SIZE else ""
    out_path = RESULTS_DIR / f"results_{PROMPT_TYPE}{suffix}.csv"
    results_df.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path}")

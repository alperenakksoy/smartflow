import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Project paths
PROJECT_ROOT = Path(__file__).parent
DATASETS_DIR = PROJECT_ROOT / "datasets"
RESULTS_DIR  = PROJECT_ROOT / "results"
LOGS_DIR     = PROJECT_ROOT / "logs"

# Ollama LLM
# OLLAMA_BASE_URL must be the HOST only (e.g. http://localhost:11434) — the
# code appends /v1 automatically. Including /v1 in the env var is safe; it
# will be stripped to avoid a double-/v1 path.
_ollama_host  = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/").removesuffix("/v1")
OLLAMA_BASE_URL = f"{_ollama_host}/v1"
OLLAMA_API_KEY  = "ollama"
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3.1")
TEMPERATURE     = 0

# Set OLLAMA_LOGPROBS=false if your Ollama version or model does not support
# logprobs (requires Ollama ≥ 0.3.0). Disabling skips confidence measurement
# from first-token logprobs; layers fall back to fixed confidence values.
LOGPROBS_ENABLED = os.getenv("OLLAMA_LOGPROBS", "true").lower() == "true"

# Layer 2 — issue classification
ISSUE_FUZZY_THRESHOLD = 60    # minimum RapidFuzz score (0-100) to accept a fuzzy match
SENTENCE_MODEL        = "all-MiniLM-L6-v2"

# Sprint 9: hierarchical 2-stage classification for debt collection.
# When True: Stage 1 selects one of 3 FDCPA-derived groups (DEBT_VALIDITY /
#   COMMUNICATION_CONDUCT / LEGAL_ACTION), Stage 2 selects within that group.
# When False: flat single-stage selection over all 11 DC issues (Sprint 8 mode).
# Rationale: reduces 11-way ambiguous selection to 3-way then 3-5-way,
#   matching FDCPA regulatory structure (§§804-810).
USE_HIERARCHICAL_DC = False


# Layer 4 — confidence gate weights (must sum to 1.0)
PRODUCT_WEIGHT = 0.35
ISSUE_WEIGHT   = 0.50
NER_WEIGHT     = 0.15

# Layer 4 — routing thresholds
AUTO_PROCESS_THRESHOLD  = 0.75
HUMAN_REVIEW_THRESHOLD  = 0.50

# Evaluation
DEFAULT_SAMPLE_SIZE = 30
DEV_SAMPLE_SIZE     = 10  # fast dev runs (~2-3 min)

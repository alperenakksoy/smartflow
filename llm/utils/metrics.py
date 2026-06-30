import numpy as np


def logprob_to_confidence(response, positive_token: str = "yes") -> float:
    """Convert first-token logprob from a Yes/No LLM response to a 0-1 confidence.

    Uses top_logprobs when available so a "No" output doesn't collapse confidence
    to near-zero when the model still assigned meaningful probability to "Yes".
    """
    try:
        token_info   = response.response_metadata["logprobs"]["content"][0]
        top_logprobs = token_info.get("top_logprobs", [])

        # Primary: find positive_token in top-k candidates (robust to "No" outputs)
        for top in top_logprobs:
            if positive_token in top["token"].strip().lower():
                return round(float(np.exp(top["logprob"])), 4)

        # Fallback: use the generated token's logprob directly
        token_text = token_info["token"].strip().lower()
        raw_prob   = float(np.exp(token_info["logprob"]))
        if positive_token in token_text:
            return round(raw_prob, 4)
        return round(1.0 - raw_prob, 4)
    except (KeyError, IndexError, TypeError):
        return 0.5


def first_token_confidence(response) -> float:
    """Return the raw probability of the first generated token.

    Falls back to 0.7 (not 0.0) when logprobs are unavailable — e.g. when
    OLLAMA_LOGPROBS=false or the model does not support logprobs. Returning
    0.0 would cause the confidence gate to classify every complaint as
    UNCLASSIFIED regardless of the actual LLM answer.
    """
    try:
        logprob = response.response_metadata["logprobs"]["content"][0]["logprob"]
        return round(float(np.exp(logprob)), 4)
    except (KeyError, IndexError, TypeError):
        return 0.7

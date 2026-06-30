from langchain_openai import ChatOpenAI

# Support both execution contexts:
#   - `uvicorn backend.main:app` from project root (llm is a package)
#   - direct script execution within llm/ (bare module names)
try:
    from llm.config import OLLAMA_BASE_URL, OLLAMA_API_KEY, OLLAMA_MODEL, TEMPERATURE, LOGPROBS_ENABLED
except ModuleNotFoundError:
    from config import OLLAMA_BASE_URL, OLLAMA_API_KEY, OLLAMA_MODEL, TEMPERATURE, LOGPROBS_ENABLED

_llm_instances = {}


def get_llm(temperature: float = None) -> ChatOpenAI:
    global _llm_instances
    temp = TEMPERATURE if temperature is None else temperature
    if temp not in _llm_instances:
        kwargs = dict(
            base_url=OLLAMA_BASE_URL,
            api_key=OLLAMA_API_KEY,
            model=OLLAMA_MODEL,
            temperature=temp,
        )
        if LOGPROBS_ENABLED:
            kwargs["logprobs"] = True
            kwargs["top_logprobs"] = 5
        _llm_instances[temp] = ChatOpenAI(**kwargs)
    return _llm_instances[temp]

from langchain_openai import ChatOpenAI
from config import OLLAMA_BASE_URL, OLLAMA_API_KEY, OLLAMA_MODEL, TEMPERATURE

_llm_instances = {}


def get_llm(temperature: float = None) -> ChatOpenAI:
    global _llm_instances
    temp = TEMPERATURE if temperature is None else temperature
    if temp not in _llm_instances:
        _llm_instances[temp] = ChatOpenAI(
            base_url=OLLAMA_BASE_URL,
            api_key=OLLAMA_API_KEY,
            model=OLLAMA_MODEL,
            temperature=temp,
            logprobs=True,
            top_logprobs=5,
        )
    return _llm_instances[temp]

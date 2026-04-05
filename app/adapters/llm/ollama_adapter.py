from typing import List
from langchain_ollama import OllamaLLM, OllamaEmbeddings
from app.core.interfaces import LLMProvider
from app.core.config import settings

class OllamaAdapter(LLMProvider):
    def __init__(self):
        self.client = OllamaLLM(base_url=settings.OLLAMA_HOST, model=settings.OLLAMA_LLM_MODEL)

    def generate(self, prompt: str, context: str) -> str:
        final_prompt = f"Context:\n{context}\n\nQuestion: {prompt}\n\nAnswer clearly and concisely:"
        return self.client.invoke(final_prompt)

    def get_embeddings(self, text: str) -> List[float]:
        embedder = OllamaEmbeddings(model=settings.OLLAMA_EMBED_MODEL, base_url=settings.OLLAMA_HOST)
        return embedder.embed_query(text)

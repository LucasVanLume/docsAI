from typing import List
from langchain_ollama import OllamaLLM
from app.core.interfaces import LLMProvider
from app.core.config import settings

class OllamaAdapter(LLMProvider):
    def __init__(self):
        self.client = OllamaLLM(base_url=settings.OLLAMA_HOST, model="tinyllama") # Using tinyllama as in original app.py

    def generate(self, prompt: str, context: str) -> str:
        final_prompt = f"Context:\n{context}\n\nQuestion: {prompt}\n\nAnswer clearly and concisely:"
        return self.client.invoke(final_prompt)

    def get_embeddings(self, text: str) -> List[float]:
        # Placeholder if we need embeddings from Ollama, but we might use Chroma's default or another provider
        # For now, let's leave it as NotImplemented or return empty if not used by ingestion yet
        raise NotImplementedError("Embedding generation via Ollama not yet implemented")

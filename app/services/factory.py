from functools import lru_cache
from app.core.config import settings, LLMProvider as LLMProviderEnum, VectorProvider as VectorProviderEnum
from app.core.interfaces import LLMProvider, VectorStoreProvider, DocumentParser
from app.adapters.llm.ollama_adapter import OllamaAdapter
from app.adapters.llm.openai_adapter import OpenAIAdapter
from app.adapters.vector.chroma_adapter import ChromaAdapter
from app.adapters.parsers.docling_parser import DoclingAdapter
from app.adapters.parsers.simple_parser import SimpleParser

def get_llm_provider() -> LLMProvider:
    if settings.LLM_PROVIDER == LLMProviderEnum.OLLAMA:
        return OllamaAdapter()
    elif settings.LLM_PROVIDER == LLMProviderEnum.OPENAI:
        return OpenAIAdapter()
    elif settings.LLM_PROVIDER == LLMProviderEnum.FAKE:
        # Implementing a simple fake provider for testing if needed, or raise error
        raise NotImplementedError("Fake provider not implemented in this factory yet")
    else:
        raise ValueError(f"Unknown LLM Provider: {settings.LLM_PROVIDER}")

def get_vector_provider() -> VectorStoreProvider:
    if settings.VECTOR_PROVIDER == VectorProviderEnum.CHROMA:
        return ChromaAdapter()
    else:
        raise ValueError(f"Unknown Vector Provider: {settings.VECTOR_PROVIDER}")

@lru_cache(maxsize=1)
def _get_docling_adapter() -> DocumentParser:
    """Returns a cached instance of DoclingAdapter to avoid reloading heavy models."""
    return DoclingAdapter()

@lru_cache(maxsize=1)
def _get_simple_parser() -> DocumentParser:
    """Returns a cached instance of SimpleParser."""
    return SimpleParser()

def get_parser(file_path: str) -> DocumentParser:
    # Logic to choose parser based on file extension or config
    # For now, try Docling, fallback to Simple
    # Or strict mapping
    if file_path.endswith(".md") or file_path.endswith(".txt"):
         return _get_simple_parser()
    
    # Check if docling wraps it
    try:
        from docling.document_converter import DocumentConverter
        return _get_docling_adapter()
    except ImportError:
        return _get_simple_parser()

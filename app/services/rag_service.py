from typing import List, Dict, Any
from app.core.interfaces import LLMProvider, VectorStoreProvider, Document
from app.services.factory import get_llm_provider, get_vector_provider

class RAGService:
    def __init__(self):
        self.llm_provider = get_llm_provider()
        self.vector_provider = get_vector_provider()

    def query(self, question: str, k: int = 5) -> Dict[str, Any]:
        # 1. search vector store
        docs = self.vector_provider.search(question, k=k)
        
        # 2. Sort results by sprint_id descending (Timeline Awareness)
        # Assuming sprint_id is in metadata. Default to 0 if missing.
        docs.sort(key=lambda x: x.metadata.get("sprint_id", 0), reverse=True)
        
        # 3. Construct Context
        context_parts = []
        sources = []
        for doc in docs:
            sprint_id = doc.metadata.get("sprint_id", 0)
            source = doc.metadata.get("filename", "unknown")
            sources.append({"sprint": sprint_id, "file": source})
            
            context_parts.append(f"Source: {source} (Sprint {sprint_id})\nContent: {doc.page_content}")
            
        context_str = "\n\n---\n\n".join(context_parts)
        
        # 5. Generate Answer
        # Prepare context with system instructions
        system_instruction = (
            "You are an assistant for an Agile software project. "
            "You will receive generic FRAGMENTS of User Stories extracted from documentation. "
            "IMPORTANT: Fragments with higher 'Sprint' numbers are newer and supersede older ones. "
            "If fragment A (Sprint 10) contradicts fragment B (Sprint 2), TRUST SPRINT 10. "
            "Always cite the Sprint number and Filename in your answer."
        )
        
        final_context = f"{system_instruction}\n\nContext:\n{context_str}"
        
        # Generate answer using the provider
        answer = self.llm_provider.generate(prompt=question, context=final_context)
        
        return {
            "answer": answer,
            "sources": sources
        }

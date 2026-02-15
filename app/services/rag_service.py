from typing import List, Dict, Any
from app.core.interfaces import LLMProvider, VectorStoreProvider, Document
from app.services.factory import get_llm_provider, get_vector_provider

class RAGService:
    def __init__(self):
        self.llm_provider = get_llm_provider()
        self.vector_provider = get_vector_provider()

    def query(self, question: str, k: int = 15) -> Dict[str, Any]:
        # 1. Broad Search (Fetch more to filter later)
        raw_docs = self.vector_provider.search(question, k=k)
        
        # 2. Threshold Filtering
        # L2 Distance: LOWER is better. 0 = identical.
        # Threshold: 1.3 is a safe bet for "somewhat relevant". > 1.4 is usually noise.
        DISTANCE_THRESHOLD = 1.3
        relevant_docs = [d for d in raw_docs if d.score is not None and d.score < DISTANCE_THRESHOLD]
        
        # 3. Handle "No Context Found" (Fallback)
        if not relevant_docs:
            return self._handle_fallback(question)

        # 4. Grouping by Source (File)
        grouped_sources = {}
        
        for doc in relevant_docs:
            source_key = doc.metadata.get("filename", "unknown")
            sprint_id = doc.metadata.get("sprint_id", 0)
            
            # Ensure sprint_id is int
            try:
                sprint_id = int(sprint_id)
            except:
                sprint_id = 0

            if source_key not in grouped_sources:
                grouped_sources[source_key] = {
                    "sprint_id": sprint_id,
                    "best_score": doc.score,
                    "chunks": []
                }
            
            # Keep track of best (lowest) score for this file
            if doc.score < grouped_sources[source_key]["best_score"]:
                grouped_sources[source_key]["best_score"] = doc.score
                
            grouped_sources[source_key]["chunks"].append(doc.page_content)

        # 5. Select Top 3 Sources
        # Sort by best_score (ascending = better match)
        sorted_sources = sorted(grouped_sources.items(), key=lambda item: item[1]["best_score"])
        top_sources = sorted_sources[:3]

        # 6. Build Context String
        context_parts = []
        final_sources_list = []
        
        for filename, data in top_sources:
            sprint_id = data["sprint_id"]
            # Limit chunks per file
            chunks_text = "\n---\n".join(data["chunks"][:3])
            
            context_block = (
                f"📄 ARQUIVO: {filename} (Sprint {sprint_id})\n"
                f"DISTÂNCIA DE RELEVÂNCIA: {data['best_score']:.2f}\n"
                f"CONTEÚDO (CHUNKS):\n{chunks_text}"
            )
            context_parts.append(context_block)
            
            final_sources_list.append({
                "sprint": sprint_id, 
                "file": filename, 
                "score": data['best_score']
            })

        full_context = "\n\n=================\n\n".join(context_parts)
        
        # 7. Generate Answer with Persona (Translated to Portuguese)
        system_instruction = (
            "Você é um Product Owner Técnico (PO) para um projeto Ágil. "
            "Seu objetivo é esclarecer requisitos baseados estritamente no contexto fornecido.\n"
            "REGRAS:\n"
            "1. Use as informações de 'ARQUIVO' e 'Sprint' fornecidas para citar suas fontes.\n"
            "2. Se houver conflito de Sprints, declare explicitamente: 'No Sprint X era A, mas no Sprint Y mudou para B'.\n"
            "3. Use negrito para termos técnicos chave (ex: **API**, **Validação**).\n"
            "4. Seja conciso e profissional."
        )
        
        final_prompt_context = f"{system_instruction}\n\nDADOS DE CONTEXTO:\n{full_context}"
        
        # Generator
        answer = self.llm_provider.generate(prompt=question, context=final_prompt_context)
        
        return {
            "answer": answer,
            "sources": final_sources_list
        }

    def _handle_fallback(self, question: str) -> Dict[str, Any]:
        """Lida com casos onde nenhum documento relevante foi encontrado."""
        system_instruction = (
            "Você é um Arquiteto de Software útil. "
            "O usuário fez uma pergunta, mas NENHUMA documentação interna específica (Histórias de Usuário) foi encontrada correspondente à consulta. "
            "1. Declare claramente: 'Não encontrei Histórias de Usuário ou requisitos específicos sobre isso na base de dados.'\n"
            "2. Então, forneça uma resposta técnica geral baseada em seu conhecimento geral de melhores práticas de desenvolvimento de software."
        )
        
        answer = self.llm_provider.generate(prompt=question, context=system_instruction)
        
        return {
            "answer": answer,
            "sources": [] # Lista vazia indica conhecimento geral
        }

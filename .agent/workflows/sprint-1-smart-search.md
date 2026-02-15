---
description: # Sprint 1: Smart Retrieval, Thresholding & Persona (The "Technical PO" Upgrade)
---

# Sprint 1: Smart Retrieval, Thresholding & Persona (The "Technical PO" Upgrade)

## 1. Context & Objective
Currently, the `RAGService` retrieves `k` chunks and feeds them directly to the LLM. This leads to:
1.  **Noise:** Irrelevant chunks are included, confusing the model.
2.  **Fragmented Context:** The LLM sees isolated sentences without knowing they belong to the same User Story (HU).
3.  **Lack of Personality:** The system acts as a generic bot, not a domain expert.

**Goal:** Implement the "Gringo Bot" search logic:
* **Thresholding:** Ignore chunks with low similarity scores (avoid hallucinations).
* **Source Grouping:** Group chunks by File/Sprint and prioritize the "Top N" files.
* **Persona:** Enforce a "Technical Product Owner" persona that cites sources strictly.

## 2. Architecture Changes

### A. Adapter Layer (`ChromaAdapter`)
* **Change:** Update `search` to return **Distances** (Scores) alongside documents.
* **Logic:** ChromaDB uses L2 Distance (Euclidean) by default. Lower is better. We need to expose this metric to the Service layer.

### B. Service Layer (`RAGService`)
* **Change:** Implement a "Re-ranking and Grouping" pipeline inside `query()`.
* **Logic:**
    1.  Fetch `k=15` raw chunks (broad search).
    2.  **Filter:** Discard chunks where `distance > 1.2` (approximate threshold for irrelevant content in MiniLM/Chroma).
    3.  **Group:** Organize remaining chunks by `filename`.
    4.  **Rank Sources:** Sort files by their *best* chunk's score. Pick Top 3 files.
    5.  **Context Builder:** Format the context hierarchically: `Sprint X > File Y > Chunks`.
    6.  **Fallback:** If no chunks pass the filter, use a "General Knowledge" prompt.

---

## 3. Implementation Steps

### Step 1: Update `app/core/interfaces.py`
We need to allow the `Document` model to carry a score.

**Action:** Update the `Document` class (or create a `ScoredDocument` wrapper, but adding a field is easier).

```python
# app/core/interfaces.py
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any

class Document(BaseModel):
    page_content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    id: Optional[str] = None
    score: Optional[float] = None  # [NEW] Field to store similarity/distance


Step 2: Update app/adapters/vector/chroma_adapter.py
Modify the search function to request and map distances.

Python
# app/adapters/vector/chroma_adapter.py

    def search(self, query: str, k: int = 5) -> List[Document]:
        # Request 'distances' in the include parameter
        results = self.collection.query(
            query_texts=[query],
            n_results=k,
            include=["documents", "metadatas", "ids", "distances"] # [NEW]
        )
        
        documents = []
        if results and results["documents"]:
            # Iterate through the first batch of results
            for i in range(len(results["documents"][0])):
                doc_content = results["documents"][0][i]
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                doc_id = results["ids"][0][i]
                
                # Extract distance
                distance = results["distances"][0][i] if results["distances"] else 0.0
                
                documents.append(Document(
                    page_content=doc_content,
                    metadata=metadata,
                    id=doc_id,
                    score=distance # [NEW] Store the distance
                ))
        
        return documents
Step 3: Refactor app/services/rag_service.py
Implement the "Smart Grouping" logic.

Python
# app/services/rag_service.py

from typing import List, Dict, Any
from app.core.interfaces import Document
from app.services.factory import get_llm_provider, get_vector_provider

class RAGService:
    def __init__(self):
        self.llm_provider = get_llm_provider()
        self.vector_provider = get_vector_provider()

    def query(self, question: str, k: int = 15) -> Dict[str, Any]:
        # 1. Broad Search (Fetch more than needed to filter later)
        raw_docs = self.vector_provider.search(question, k=k)
        
        # 2. Threshold Filtering
        # In Chroma (L2 Distance), LOWER is better. 0 = identical.
        # Threshold: 1.2 is a safe bet for "somewhat relevant". > 1.4 is usually noise.
        DISTANCE_THRESHOLD = 1.3 
        relevant_docs = [d for d in raw_docs if d.score is not None and d.score < DISTANCE_THRESHOLD]
        
        # 3. Handle "No Context Found" (Fallback)
        if not relevant_docs:
            return self._handle_fallback(question)

        # 4. Grouping by Source (File)
        # We want to present "User Story X" with its 3 best chunks, not 3 isolated sentences.
        grouped_sources = {}
        
        for doc in relevant_docs:
            source_key = doc.metadata.get("filename", "unknown")
            if source_key not in grouped_sources:
                grouped_sources[source_key] = {
                    "sprint_id": doc.metadata.get("sprint_id", 0),
                    "best_score": doc.score, # Track best score for sorting
                    "chunks": []
                }
            
            # Keep track of the best (lowest) score for this file
            if doc.score < grouped_sources[source_key]["best_score"]:
                grouped_sources[source_key]["best_score"] = doc.score
                
            grouped_sources[source_key]["chunks"].append(doc.page_content)

        # 5. Select Top 3 Sources
        # Sort by best_score (ascending because lower distance is better)
        sorted_sources = sorted(grouped_sources.items(), key=lambda item: item[1]["best_score"])
        top_sources = sorted_sources[:3]

        # 6. Build Context String
        context_parts = []
        final_sources_list = []
        
        for filename, data in top_sources:
            sprint_id = data["sprint_id"]
            # Limit to top 3 chunks per file to save context window
            chunks_text = "\n---\n".join(data["chunks"][:3]) 
            
            context_block = (
                f"📄 FILE: {filename} (Sprint {sprint_id})\n"
                f"RELEVANCE DISTANCE: {data['best_score']:.2f}\n"
                f"CONTENT CHUNKS:\n{chunks_text}"
            )
            context_parts.append(context_block)
            
            final_sources_list.append({"sprint": sprint_id, "file": filename, "score": data['best_score']})

        full_context = "\n\n=================\n\n".join(context_parts)
        
        # 7. Generate Answer with Persona
        system_instruction = (
            "You are a Technical Product Owner (PO) assistant for an Agile project. "
            "Your goal is to clarify requirements based strictly on the provided context.\n"
            "RULES:\n"
            "1. Use the provided 'FILE' and 'Sprint' information to cite your sources.\n"
            "2. If Sprints conflict, explicitly state: 'In Sprint X it was A, but in Sprint Y it changed to B'.\n"
            "3. Use bold for key technical terms (e.g., **API**, **Validation**).\n"
            "4. Be concise and professional."
        )
        
        final_prompt_context = f"{system_instruction}\n\nCONTEXT DATA:\n{full_context}"
        
        answer = self.llm_provider.generate(prompt=question, context=final_prompt_context)
        
        return {
            "answer": answer,
            "sources": final_sources_list
        }

    def _handle_fallback(self, question: str) -> Dict[str, Any]:
        """Handles cases where no relevant documents were found."""
        system_instruction = (
            "You are a helpful Software Architect. "
            "The user asked a question, but NO specific internal documentation (User Stories) was found matching the query. "
            "1. Clearly state: 'I could not find specific User Stories or requirements about this in the database.'\n"
            "2. Then, provide a general technical answer based on your general knowledge of software development best practices."
        )
        
        answer = self.llm_provider.generate(prompt=question, context=system_instruction)
        
        return {
            "answer": answer,
            "sources": [] # Empty sources indicates general knowledge
        }
4. Verification Plan
Threshold Test: Ask a nonsense question (e.g., "How to bake a cake?").

Expected: The query method should filter all docs (scores > 1.3) and trigger _handle_fallback. The response should start with "I could not find specific User Stories...".

Grouping Test: Ask a broad question about a feature (e.g., "Login Rules").

Expected: The context passed to LLM (if you print it) should show FILE: Login.md followed by multiple chunks, rather than Chunk 1, Chunk 2 mixed up.

Persona Test: Ask a technical question.

Expected: Response uses bold text for terms and cites the Sprint ID.
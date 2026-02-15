---
description: # Sprint 3: Small-to-Big Retrieval (The "Big Picture" Upgrade)
---

# Sprint 3: Small-to-Big Retrieval (The "Big Picture" Upgrade)

## 1. Context & Objective
Currently, the system chunks documents into small fragments (~1000 chars).
* **Problem:** If a user asks "Summarize the Billing Feature" or "What is the main goal of Sprint 20?", standard retrieval might fail because no single small chunk contains the full answer. The "meaning" is distributed across the whole file.
* **Solution:** Implement the **Small-to-Big** strategy (inspired by the reference article).
    1.  **Generate Summaries:** Use an LLM to create a concise summary of each File/HU during ingestion.
    2.  **Index Summaries:** Store these summaries in the Vector Database.
    3.  **Holistic Retrieval:** When a user asks a broad question, the system matches the *Summary* first (which describes the whole), ensuring the correct document is found even if specific keywords are scattered.

## 2. Architecture Changes

### A. New Component: `SummarizationService`
* **Role:** Takes a full text document and outputs a 3-5 sentence summary using the LLM.
* **Prompt:** "Summarize this technical document focusing on business rules and main objectives."

### B. Ingestion Layer Update
* **Logic:**
    1.  Parse File -> Full Text.
    2.  **Generate Summary** (New Step).
    3.  Create a `Document` for the Summary (Metadata: `type="summary"`).
    4.  Chunk the Full Text as before (Metadata: `type="chunk"`).
    5.  Ingest **both** Summary and Chunks into ChromaDB.

### C. Retrieval Layer Update
* **Logic:** The search now retrieves both *Summaries* (high-level context) and *Chunks* (details). The `RAGService` treats them equally, allowing the LLM to see the "Big Picture" alongside the details.

---

## 3. Implementation Steps

### Step 1: Create `app/services/summarization_service.py`
This service handles the LLM call to condense text.

```python
# app/services/summarization_service.py
from app.services.factory import get_llm_provider

class SummarizationService:
    def __init__(self):
        self.llm = get_llm_provider()

    def generate_summary(self, text: str) -> str:
        # Limit text to avoid context overflow during summarization
        safe_text = text[:12000] 
        
        system_instruction = (
            "You are a Technical Writer. Summarize the following software documentation "
            "in 3 to 5 concise sentences. Focus on: \n"
            "1. The main feature or goal.\n"
            "2. Key validation rules or entities involved.\n"
            "3. Any specific Sprint mention.\n"
            "Do NOT add preamble like 'Here is the summary'. Just output the summary."
        )
        
        prompt = f"DOCUMENT CONTENT:\n{safe_text}"
        
        try:
            return self.llm.generate(prompt=prompt, context=system_instruction)
        except Exception as e:
            print(f"Summarization failed: {e}")
            return "Summary unavailable."



Step 2: Update app/services/ingestion_service.py
Integrate the summarization step into the pipeline.

Python
# app/services/ingestion_service.py

# ... imports ...
from app.services.summarization_service import SummarizationService # [NEW]

class IngestionService:
    def __init__(self):
        self.vector_provider = get_vector_provider()
        self.summarizer = SummarizationService() # [NEW]

    def ingest_directory(self, directory_path: str) -> int:
        # ... setup splitters ...
        
        for root, _, files in os.walk(directory_path):
            for file in files:
                # ... check file type ...
                try:
                    # A. Parse File
                    parser = get_parser(file_path)
                    raw_documents = parser.parse(file_path)
                    sprint_id = self._extract_sprint_id(file_path)
                    
                    final_chunks = []

                    for raw_doc in raw_documents:
                        full_content = raw_doc.page_content
                        
                        # [NEW STEP] B. Generate & Index Summary
                        # We treat the summary as a special "Parent" document
                        print(f"Generating summary for {file}...")
                        summary_text = self.summarizer.generate_summary(full_content)
                        
                        summary_metadata = raw_doc.metadata.copy()
                        summary_metadata.update({
                            "sprint_id": sprint_id,
                            "source": file_path,
                            "filename": file,
                            "type": "summary", # Flag to identify this doc
                            "is_parent": True
                        })
                        
                        final_chunks.append(Document(
                            page_content=f"**DOCUMENT SUMMARY**: {summary_text}",
                            metadata=summary_metadata
                        ))

                        # C. Standard Chunking (Existing Logic)
                        md_chunks = markdown_splitter.split_text(full_content)
                        recursive_chunks = text_splitter.split_documents(md_chunks)
                        
                        for chunk in recursive_chunks:
                            # ... (keep existing header context logic) ...
                            
                            chunk_metadata = raw_doc.metadata.copy()
                            chunk_metadata.update(chunk.metadata)
                            chunk_metadata["sprint_id"] = sprint_id
                            chunk_metadata["source"] = file_path
                            chunk_metadata["filename"] = file
                            chunk_metadata["type"] = "chunk" # Flag
                            
                            final_chunks.append(Document(
                                page_content=chunk.page_content, # Content already has context injected from Sprint 1/2
                                metadata=chunk_metadata
                            ))

                    # D. Save All
                    if final_chunks:
                        self.vector_provider.add_documents(final_chunks)
                        # ... logging ...

Step 3: Verify app/services/rag_service.py
No major code changes required here, but the "Context Builder" logic we built in Sprint 1 will naturally pick up these summaries because they are just documents in ChromaDB.

Result: When searching "What is the goal of Sprint 20?", the vector search will likely hit the **DOCUMENT SUMMARY** document first because it matches the semantic meaning of the whole topic better than any individual code chunk.

4. Verification Plan
Re-Ingest Data:

Action: Run /ingest again on your dataset.

Expected Log: You should see "Generating summary for..." in the console logs.

Idempotency Check: Since we changed the content structure (added summaries), new IDs will be generated. The logic handles this gracefully (new entries), but ideally, you might want to clear the DB or rely on the hash updates.

Broad Question Test:

Query: "Resuma as mudanças da Sprint 10" (Summarize changes in Sprint 10).

Expected Behavior: The Retrieval step should pull the document with type="summary".

Expected Answer: The LLM should provide a coherent, high-level answer instead of stitching together random validation rules.

Detail Question Test:

Query: "Qual o campo obrigatório no cadastro?"

Expected Behavior: The Retrieval step should pull the documents with type="chunk".

Expected Answer: Specific technical details are preserved.
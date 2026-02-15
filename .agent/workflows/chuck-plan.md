---
description: # Implementation Plan - DocsAI: Hybrid Chunking & Idempotency Strategy
---

# Implementation Plan - DocsAI: Hybrid Chunking & Idempotency Strategy

## 1. Context & Objective
The current ingestion pipeline treats whole files as single documents. This causes two issues:
1.  **Context Window Overflow:** Large User Stories (HUs) exceed the embedding model's limit, leading to poor retrieval.
2.  **Duplicate Data:** Re-running ingestion creates duplicate entries because IDs are randomized (`uuid4`).

**Goal:** Implement a **Hybrid Chunking Strategy** (Semantic Markdown + Recursive) to improve retrieval granularity and enforce **Idempotency** using deterministic IDs.

## 2. Technical Architecture

### A. Hybrid Chunking Pipeline
We will transform the `IngestionService` to follow this logic:
1.  **Parse:** Convert file to Markdown (via Docling/Simple).
2.  **Semantic Split:** Split by headers (`#`, `##`, `###`) to preserve logical sections like "Acceptance Criteria".
3.  **Safety Split:** Recursively split chunks > 1000 chars to fit embedding models.
4.  **Context Injection:** Prepend the parent header path (e.g., `Context: Feature X > Validation Rules`) to the chunk text so isolated fragments retain meaning.

### B. Idempotency (Deduplication)
In `ChromaAdapter`, we will replace `uuid4` with a **MD5 Hash** derived from `file_path + chunk_content`. This ensures that processing the same file twice produces the same IDs, preventing duplicates.

## 3. Implementation Steps

### Step 1: Add Dependencies
Update `requirements.txt` to include the text splitting library.

```text
langchain-text-splitters
Step 2: Update app/services/ingestion_service.py
Replace the ingest_directory method with the new chunking logic.

Changes Required:

Import MarkdownHeaderTextSplitter and RecursiveCharacterTextSplitter.

Implement the nested splitting loop.

Inject header context into page_content.

Python
import os
import re
from typing import List
from app.core.interfaces import Document
from app.services.factory import get_vector_provider, get_parser

# [NEW IMPORTS]
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

class IngestionService:
    def __init__(self):
        self.vector_provider = get_vector_provider()

    def ingest_directory(self, directory_path: str) -> int:
        total_docs = 0
        
        # 1. Configure Semantic Splitter (Markdown)
        headers_to_split_on = [
            ("#", "Header 1"),
            ("##", "Header 2"),
            ("###", "Header 3"),
        ]
        markdown_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=headers_to_split_on)

        # 2. Configure Safety Splitter (Recursive)
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )

        for root, _, files in os.walk(directory_path):
            for file in files:
                if file.startswith("."): continue
                
                file_path = os.path.join(root, file)
                
                try:
                    # A. Parse File
                    parser = get_parser(file_path)
                    raw_documents = parser.parse(file_path) 
                    sprint_id = self._extract_sprint_id(file_path)
                    
                    final_chunks = []

                    for raw_doc in raw_documents:
                        # B. Split by Markdown Headers
                        md_chunks = markdown_splitter.split_text(raw_doc.page_content)

                        # C. Recursively Split Large Chunks
                        recursive_chunks = text_splitter.split_documents(md_chunks)

                        # D. Enrich & Inject Context
                        for chunk in recursive_chunks:
                            # Extract headers to form a context string
                            header_keys = [k for k in chunk.metadata.keys() if k.startswith("Header")]
                            header_context = " > ".join([chunk.metadata[k] for k in header_keys])
                            
                            # Prepend context to content
                            if header_context:
                                enriched_content = f"Context: {header_context}\nContent: {chunk.page_content}"
                            else:
                                enriched_content = chunk.page_content

                            # Merge Metadata
                            final_metadata = raw_doc.metadata.copy()
                            final_metadata.update(chunk.metadata)
                            final_metadata["sprint_id"] = sprint_id
                            final_metadata["source"] = file_path
                            final_metadata["filename"] = file
                            
                            # Clean up header keys from metadata (optional, to keep DB clean)
                            # for k in header_keys: del final_metadata[k]

                            final_chunks.append(Document(
                                page_content=enriched_content,
                                metadata=final_metadata
                            ))

                    # E. Save to Vector Store
                    if final_chunks:
                        if self.vector_provider.add_documents(final_chunks):
                            total_docs += len(final_chunks)
                            print(f"Ingested {file} (Sprint {sprint_id}) - {len(final_chunks)} chunks")

                except Exception as e:
                    print(f"Failed to ingest {file_path}: {e}")

        return total_docs

    def _extract_sprint_id(self, file_path: str) -> int:
        match = re.search(r"Sprint\s*(\d+)", file_path, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return 0
Step 3: Update app/adapters/vector/chroma_adapter.py
Implement deterministic ID generation to prevent duplicates.

Changes Required:

Import hashlib.

Generate MD5 hash from source + content.

Python
from typing import List
import chromadb
import uuid
import hashlib # [NEW IMPORT]
from app.core.interfaces import VectorStoreProvider, Document
from app.core.config import settings

class ChromaAdapter(VectorStoreProvider):
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
        self.collection = self.client.get_or_create_collection("docs")

    def add_documents(self, chunks: List[Document]) -> bool:
        try:
            documents = [doc.page_content for doc in chunks]
            metadatas = [doc.metadata for doc in chunks]
            
            # [NEW LOGIC] Deterministic IDs
            ids = []
            for doc in chunks:
                if doc.id:
                    ids.append(doc.id)
                else:
                    # Create hash based on source path and content content
                    unique_string = f"{doc.metadata.get('source', '')}_{doc.page_content}"
                    doc_hash = hashlib.md5(unique_string.encode("utf-8")).hexdigest()
                    ids.append(doc_hash)
            
            self.collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )
            return True
        except Exception as e:
            print(f"Error adding documents to Chroma: {e}")
            return False

    def search(self, query: str, k: int = 4) -> List[Document]:
        # ... (keep existing search logic) ...
        # Ensure result parsing matches the new structure
        results = self.collection.query(query_texts=[query], n_results=k)
        
        documents = []
        if results and results["documents"]:
            for i in range(len(results["documents"][0])):
                documents.append(Document(
                    page_content=results["documents"][0][i],
                    metadata=results["metadatas"][0][i] if results["metadatas"] else {},
                    id=results["ids"][0][i]
                ))
        return documents
Step 4: Update app/services/rag_service.py
Adjust the System Prompt to reflect that the LLM is receiving fragments, not whole documents.

Changes Required:

Update system_instruction text.

Python
# In method query():
        
        # ... sorting logic ...

        system_instruction = (
            "You are an assistant for an Agile software project. "
            "You will receive generic FRAGMENTS of User Stories extracted from documentation. "
            "IMPORTANT: Fragments with higher 'Sprint' numbers are newer and supersede older ones. "
            "If fragment A (Sprint 10) contradicts fragment B (Sprint 2), TRUST SPRINT 10. "
            "Always cite the Sprint number and Filename in your answer."
        )
        
        # ... generation logic ...
4. Verification Plan
Install: Run pip install langchain-text-splitters.

Ingest: Run the ingestion on a folder containing a structured HU (Markdown/Docx).

Check: Logs should show multiple chunks for a single file (e.g., "Ingested file.md - 5 chunks").

Idempotency: Run the ingestion again on the same folder.

Check: Use a simple script to check len(collection.get()['ids']). The count should not increase on the second run.

Query: Ask a question about a specific section (e.g., "What are the validation rules?").

Check: The LLM should accurately retrieve the specific rule fragment due to the "Header Context" injection.
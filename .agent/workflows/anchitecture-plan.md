---
description: Implementation Plan - DocsAI (Modular Timeline-Aware RAG)
---

# Implementation Plan - DocsAI (Modular Timeline-Aware RAG)

## 1. Goal Description
Build an internal RAG tool for querying Agile User Stories (HUs) organized by Sprints. 
**Key Requirements:**
1.  **Timeline-Awareness:** The system must resolve conflicting rules by prioritizing newer Sprints (via file path metadata).
2.  **Vendor Agnostic:** The architecture must allow seamless swapping of LLMs (Ollama/OpenAI) and Vector Stores (Chroma/FAISS/PGVector) through configuration, without changing business logic.
3.  **High-Fidelity Parsing:** Use `Docling` to preserve tables/structures from HUs.

## 2. Architecture Principles
* **Clean Architecture:** Strict dependency rule. Core logic depends on abstractions, not concretions.
* **Repository Pattern:** Abstract the Vector Database access.
* **Strategy Pattern:** Encapsulate the Parsing and LLM generation logic.
* **Factory Pattern:** Use factories to instantiate the correct adapters based on `env` variables.

## 3. Proposed Structure

### Layer 1: Core & Interfaces (The Contract)
*Defines HOW the system behaves, not who implements it.*

* **`app/core/config.py`**
    * Settings via `pydantic-settings`.
    * `LLM_PROVIDER`: Enum (ollama, openai, fake).
    * `VECTOR_PROVIDER`: Enum (chroma, postgres).
* **`app/core/interfaces.py`**
    * `LLMProvider(ABC)`:
        * `generate(prompt: str, context: str) -> str`
        * `get_embeddings(text: str) -> List[float]` (Optional, if decoupling embedding from DB).
    * `VectorStoreProvider(ABC)`:
        * `add_documents(chunks: List[Document]) -> bool`
        * `search(query: str, k: int) -> List[Document]`
        * *Note:* `Document` must be a generic Pydantic model, not a library-specific object.
    * `DocumentParser(ABC)`:
        * `parse(file_path: str) -> List[Document]`

### Layer 2: Adapters (The Implementations)
*Where the specific libraries live. Can be swapped easily.*

* **`app/adapters/llm/`**
    * `ollama_adapter.py`: Implements `LLMProvider` using `langchain_ollama`.
    * `openai_adapter.py`: Implements `LLMProvider` using `langchain_openai`.
* **`app/adapters/vector/`**
    * `chroma_adapter.py`: Implements `VectorStoreProvider` using `chromadb`.
* **`app/adapters/parsers/`**
    * `docling_parser.py`: Implements `DocumentParser` using `docling`.
    * `simple_parser.py`: Fallback using standard loaders.

### Layer 3: Services (The Business Logic)
*The pure logic that orchestrates the interfaces.*

* **`app/services/factory.py`**
    * `get_llm_provider() -> LLMProvider`: Reads config and returns the correct adapter.
    * `get_vector_provider() -> VectorStoreProvider`.
* **`app/services/ingestion_service.py`**
    * `FolderCrawler`: Logic to walk directories.
    * **Timeline Logic:** Extracts `Sprint ID` from paths.
    * Calls `DocumentParser.parse()` -> Enriches Metadata -> Calls `VectorStoreProvider.add_documents()`.
* **`app/services/rag_service.py`**
    * `TimelineRetrieval`:
        1. Calls `VectorStoreProvider.search(query, k=10)`.
        2. **Sorts results** by `metadata['sprint_id']` (Descending).
        3. Constructs the prompt with explicit "Latest Sprint" instructions.
        4. Calls `LLMProvider.generate()`.

### Layer 4: Presentation (API & UI)
* **`app/api/`**: FastAPI endpoints (`/ingest`, `/chat`).
* **`app/ui/`**: Streamlit dashboard.

## 4. Implementation Steps for Agent

### Phase 1: Foundation (Interfaces)
1.  Setup `pydantic` settings for `LLM_PROVIDER` and `DB_PATH`.
2.  Define the Abstract Base Classes (ABCs) in `interfaces.py`. **Do not import LangChain here.** Keep interfaces clean.

### Phase 2: The Adapters (Plug-ins)
3.  Implement `OllamaAdapter` (using `langchain-ollama`).
4.  Implement `ChromaAdapter` (using `langchain-chroma`).
5.  Implement `DoclingAdapter`.

### Phase 3: The "Brain" (Services)
6.  Create `IngestionService`:
    * Implement Regex for `Sprint (\d+)`.
    * Ensure metadata injection: `{sprint: int, source: str}`.
7.  Create `RAGService`:
    * Implement the re-ranking logic (Time-aware sorting).

### Phase 4: Integration
8.  Connect FastAPI endpoints to the Services.
9.  Build Streamlit UI to visualize the "Source Sprint" in the chat response.

## 5. Verification Scenarios
* **Modularity Test:** Change `.env` from `LLM_PROVIDER=ollama` to `fake` (mock). System should still run without errors.
* **Timeline Test:** Ingest "Sprint 1: Button is Blue" and "Sprint 2: Button is Red". Query "Color?". Result must be "Red" with citation to Sprint 2.
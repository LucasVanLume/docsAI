---
description: # Sprint 2: Intent Classification & Caching (The "Gatekeeper")
---

# Sprint 2: Intent Classification & Caching (The "Gatekeeper")

## 1. Context & Objective
Currently, every user message triggers the full RAG pipeline (Embedding -> Search -> LLM Generation). This is inefficient for simple interactions (greetings) and redundant for repeated questions.

**Goal:** Implement the "Gatekeeper" architecture described in the "Gringo Bot" reference.
* **Intent Classification:** Determine *what* the user wants before searching.
* **Caching:** Return instant answers for repeated queries (O(1) complexity).
* **Routing:** * `GREETING` → Instant static response.
    * `TECHNICAL` → Full RAG.
    * `OFF_TOPIC` → Polite refusal/deflection.

## 2. Architecture Changes

### A. New Component: `IntentService`
* **Role:** Uses a fast/cheap LLM call (or the same local LLM with a strict system prompt) to categorize the input.
* **Categories:**
    * `GREETING`: "Oi", "Bom dia", "E aí".
    * `TECHNICAL`: Questions about Sprints, HUs, Rules, Code.
    * `OFF_TOPIC`: Questions unrelated to the project (e.g., "Cooking recipes").

### B. New Component: `CacheLayer`
* **Role:** Store User Query (Hash) -> Final Answer.
* **Strategy:** In-memory LRU (Least Recently Used) cache with a TTL (Time To Live).

### C. Updated Flow (`api/main.py`)
Old: `Request -> RAGService -> Response`
New: `Request -> Cache Check -> IntentService -> (Static Response OR RAGService) -> Response`

---

## 3. Implementation Steps

### Step 1: Add Dependencies
We need a library for efficient caching.

**Action:** Add `cachetools` to `requirements.txt`.
```text
cachetools



Step 2: Create app/services/intent_service.py
This service prompts the LLM to act as a classifier.

Python
# app/services/intent_service.py
from enum import Enum
from app.services.factory import get_llm_provider

class IntentType(str, Enum):
    GREETING = "GREETING"
    TECHNICAL = "TECHNICAL"
    OFF_TOPIC = "OFF_TOPIC"

class IntentService:
    def __init__(self):
        self.llm = get_llm_provider()

    def classify(self, query: str) -> IntentType:
        system_prompt = (
            "You are a Semantic Router. Your job is to classify the user's input into one of three categories:\n"
            "1. GREETING: Hello, Hi, Good morning, simple pleasantries.\n"
            "2. TECHNICAL: Any question regarding software, rules, project sprints, HUs, code, or documentation.\n"
            "3. OFF_TOPIC: Requests unrelated to the software project (e.g., jokes, cooking, weather).\n\n"
            "IMPORTANT: Reply ONLY with the category name. Do not add punctuation or explanation."
        )
        
        # We use a distinct context for classification to keep it lightweight
        try:
            response = self.llm.generate(prompt=f"Input: {query}", context=system_prompt)
            cleaned_response = response.strip().upper().replace(".", "")
            
            # Simple keyword safeguard if LLM is verbose
            if "GREETING" in cleaned_response: return IntentType.GREETING
            if "TECHNICAL" in cleaned_response: return IntentType.TECHNICAL
            if "OFF_TOPIC" in cleaned_response: return IntentType.OFF_TOPIC
            
            return IntentType.TECHNICAL # Default fallback
        except:
            return IntentType.TECHNICAL # Fail-safe
Step 3: Create app/core/cache.py
Implement a simple LRU cache.

Python
# app/core/cache.py
from cachetools import TTLCache

# Cache up to 100 items for 1 hour (3600 seconds)
# This prevents "stale" answers if HUs are updated frequently.
response_cache = TTLCache(maxsize=100, ttl=3600)

def get_cached_response(query: str):
    return response_cache.get(query)

def set_cached_response(query: str, response: dict):
    response_cache[query] = response
Step 4: Refactor app/api/main.py (The Orchestrator)
Update the /chat endpoint to use the new flow.

Python
# app/api/main.py

from app.services.intent_service import IntentService, IntentType
from app.core.cache import get_cached_response, set_cached_response
import random

# ... imports ...

@app.post(f"{settings.API_V1_STR}/chat")
def chat(request: ChatRequest):
    # 1. CHECK CACHE
    cached = get_cached_response(request.question)
    if cached:
        return cached

    # 2. CLASSIFY INTENT
    intent_service = IntentService()
    intent = intent_service.classify(request.question)

    response_payload = {}

    # 3. ROUTE REQUEST
    if intent == IntentType.GREETING:
        greetings = [
            "Olá! Sou o assistente do projeto. Como posso ajudar com as HUs hoje?",
            "Oi! Estou pronto para tirar dúvidas sobre as Sprints.",
            "Olá! Pergunte-me qualquer coisa sobre a documentação."
        ]
        response_payload = {
            "answer": random.choice(greetings),
            "sources": []
        }

    elif intent == IntentType.OFF_TOPIC:
        response_payload = {
            "answer": "Desculpe, sou um assistente focado no Projeto eTrânsito/SEFA. Só posso responder sobre HUs, Sprints e Regras de Negócio.",
            "sources": []
        }

    else: # TECHNICAL (Default)
        rag_service = RAGService()
        try:
            # The heavy lifting happens here
            response_payload = rag_service.query(request.question)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    # 4. SET CACHE (Only for successful technical answers or consistent greetings)
    set_cached_response(request.question, response_payload)

    return response_payload
4. Verification Plan
Greeting Test: Send "Bom dia".

Expected: Instant response from the random list. No logs of "Chroma Search" or "Embedding" in the console.

Off-Topic Test: Send "Receita de lasanha".

Expected: Polite refusal ("Desculpe, sou um assistente focado...").

Technical Test: Send "Como funciona a regra de Login?".

Expected: Full RAG response with sources (Sprint X, File Y).

Cache Test: Send "Como funciona a regra de Login?" again.

Expected: Response appears instantly. Console logs should NOT show "Ingesting" or "Searching Vector Store".
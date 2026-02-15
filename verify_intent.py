import sys
import time
from app.services.intent_service import IntentService, IntentType
from app.core.cache import response_cache

# 1. Mock Intent Service BEFORE importing main
# This ensures that when main imports IntentService, it gets the mock
class MockIntentService:
    def classify(self, query: str):
        if "Bom dia" in query: return IntentType.GREETING
        if "lasanha" in query: return IntentType.OFF_TOPIC
        return IntentType.TECHNICAL

import app.services.intent_service as intent_module
intent_module.IntentService = MockIntentService

# 2. Now import main
from app.api.main import chat, ChatRequest

def verify_intent_and_cache():
    print("--- Verifying Intent & Cache ---", flush=True)
    req_greet = ChatRequest(question="Bom dia")
    start = time.time()
    res_greet = chat(req_greet)
    duration = time.time() - start
    print(f"Response: {res_greet['answer']}", flush=True)
    print(f"Time: {duration:.4f}s", flush=True)
    if duration < 1.0 and not res_greet['sources']:
        print("SUCCESS: Fast greeting response.", flush=True)
    else:
        print("WARNING: Greeting might be slow or used RAG.", flush=True)

    # 2. Off-Topic Test
    print("\n[TEST 2] Off-Topic (Should be polite refusal)", flush=True)
    req_off = ChatRequest(question="Receita de lasanha")
    res_off = chat(req_off)
    print(f"Response: {res_off['answer']}", flush=True)
    if "Desculpe" in res_off['answer']:
        print("SUCCESS: Off-topic refused.", flush=True)
    else:
         print("FAILURE: Off-topic not refused.", flush=True)

    # 3. Technical & Cache Test
    print("\n[TEST 3] Technical & Cache", flush=True)
    # Mock RAG Service for verification to avoid full DB/LLM connection
    import app.api.main as main_module
    
    class MockRAGService:
        def query(self, question: str):
            time.sleep(1.0) # Simulate work
            return {"answer": "Technical Answer", "sources": []}
            
    # Swap real RAGService with Mock
    original_rag = main_module.RAGService
    main_module.RAGService = MockRAGService

    question = "O que é validação?"
    print(f"Asking: {question}", flush=True)
    
    # First call - Should hit mock and wait 1s
    start = time.time()
    try:
        res_tech_1 = chat(ChatRequest(question=question))
        time_1 = time.time() - start
        print(f"Call 1 Time: {time_1:.4f}s", flush=True)
    except Exception as e:
        print(f"Call 1 Failed: {e}", flush=True)
        time_1 = 0
    
    # Second call - Should be instant (Cache)
    start = time.time()
    res_tech_2 = chat(ChatRequest(question=question))
    time_2 = time.time() - start
    print(f"Call 2 Time: {time_2:.4f}s", flush=True)
    
    if time_2 < 0.1: # Cache read is sub-millisecond usually
        print("SUCCESS: Cache hit (Instant response).", flush=True)
    else:
        print("FAILURE: Cache miss or slow.", flush=True)
    
    # Restore original
    main_module.RAGService = original_rag

if __name__ == "__main__":
    original_stdout = sys.stdout
    with open("verification_intent.txt", "w", encoding="utf-8") as f:
        sys.stdout = f
        try:
            verify_intent_and_cache()
            print("\nVerification Complete.")
        except Exception as e:
            print(f"Verification Failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            sys.stdout = original_stdout

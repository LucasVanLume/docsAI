import sys
from app.services.rag_service import RAGService
from app.core.interfaces import LLMProvider

class MockLLM(LLMProvider):
    def generate(self, prompt: str, context: str) -> str:
        return "Mock Answer based on context."
    def get_embeddings(self, text: str) -> list[float]:
        return [0.1] * 384

def verify_smart_search():
    print("--- Verifying Smart Search ---")
    
    # Inject Mock LLM
    service = RAGService()
    service.llm_provider = MockLLM()
    
    # 1. Threshold Test (Fallback)

    print("\n[TEST 1] Threshold / Fallback")
    query_nonsense = "xyz123abc cake recipe" # Should trigger fallback
    result_fallback = service.query(query_nonsense)
    print(f"Query: {query_nonsense}")
    print(f"Sources found: {len(result_fallback['sources'])}")
    if not result_fallback['sources']:
        print("SUCCESS: No sources returned (Fallback triggered).")
    else:
        print(f"FAILURE: Sources returned: {result_fallback['sources']}")
        
    # 2. Grouping & Context Test
    print("\n[TEST 2] Grouping & Context")
    query_valid = "Validation" # Should find the dummy story
    result_valid = service.query(query_valid)
    print(f"Query: {query_valid}")
    print(f"Sources found: {len(result_valid['sources'])}")
    
    if result_valid['sources']:
        first_source = result_valid['sources'][0]
        print(f"First Source: {first_source}")
        if 'score' in first_source and 'sprint' in first_source:
             print("SUCCESS: Source contains score and sprint.")
        else:
             print("FAILURE: Source missing metadata.")
    else:
        print("WARNING: No sources found for valid query. Did previous ingestion work?")

if __name__ == "__main__":
    original_stdout = sys.stdout
    with open("verification_smart_search.txt", "w", encoding="utf-8") as f:
        sys.stdout = f
        try:
            verify_smart_search()
            print("\nVerification Complete.")
        except Exception as e:
            print(f"Verification Failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            sys.stdout = original_stdout

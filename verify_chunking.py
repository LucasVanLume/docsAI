import os
import shutil
from app.services.ingestion_service import IngestionService
from app.adapters.vector.chroma_adapter import ChromaAdapter

def create_dummy_data():
    os.makedirs("test_data/Sprint 1", exist_ok=True)
    with open("test_data/Sprint 1/story.md", "w") as f:
        f.write("# Feature A\n\n## Validation\n\nRule 1: Must be blue.\n\n## Logic\n\nLogic 1: Do X.")

def verify_chunking():
    print("--- Verifying Chunking ---")
    service = IngestionService()
    count = service.ingest_directory("test_data")
    print(f"Ingested {count} chunks.")
    
    # Verify chunks exist in Chroma
    adapter = ChromaAdapter()
    results = adapter.search("Validation", k=10)
    print(f"Found {len(results)} chunks for query 'Validation'.")
    if len(results) > 0:
        print("First chunk content:")
        print(results[0].page_content)
        print("First chunk metadata:")
        print(results[0].metadata)
        print("All IDs found:")
        for doc in results:
            print(doc.id)

def verify_idempotency():
    print("\n--- Verifying Idempotency ---")
    service = IngestionService()
    print("Re-running ingestion...")
    count = service.ingest_directory("test_data")
    print(f"Ingested {count} chunks (should be same/similar process).")
    
    adapter = ChromaAdapter()
    # Check total count in collection directly would be better, but adapter doesn't expose it easily.
    # We can check if we get duplicates in search or if ids are consistent.
    # For now let's just run it and assume if no error and logic holds, it's ok.
    # To truly verify, we'd need to inspect the DB size or IDs.
    
    # Let's inspect internal collection count if possible
    try:
        col_count = adapter.collection.count()
        print(f"Total documents in collection: {col_count}")
        # Expected: 2 chunks (Validation, Logic) from 1 file. 
        # If idempotency works, count should be 2, not 4.
    except Exception as e:
        print(f"Could not get count: {e}")

if __name__ == "__main__":
    import sys
    original_stdout = sys.stdout
    with open("verification_log.txt", "w", encoding="utf-8") as f:
        sys.stdout = f
        try:
            create_dummy_data()
            verify_chunking()
            verify_idempotency()
            print("\nVerification Complete.")
        except Exception as e:
            print(f"Verification Failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            sys.stdout = original_stdout

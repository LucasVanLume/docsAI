from typing import List
import chromadb
from chromadb.config import Settings
from chromadb.api.types import EmbeddingFunction, Documents, Embeddings
from langchain_ollama import OllamaEmbeddings
from app.core.interfaces import VectorStoreProvider, Document
from app.core.config import settings
import uuid
import hashlib

class OllamaChromaEmbedder(EmbeddingFunction):
    def __init__(self):
        self.embedder = OllamaEmbeddings(
            model=settings.OLLAMA_EMBED_MODEL,
            base_url=settings.OLLAMA_HOST
        )
        
    def __call__(self, input: Documents) -> Embeddings:
        return self.embedder.embed_documents(input)

class ChromaAdapter(VectorStoreProvider):
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
        self.collection = self.client.get_or_create_collection(
            name="docs",
            embedding_function=OllamaChromaEmbedder()
        )

    def add_documents(self, chunks: List[Document]) -> bool:
        try:
            documents = [doc.page_content for doc in chunks]
            metadatas = [doc.metadata for doc in chunks]
            
            # [LOGICA NOVA] IDs Determinísticos
            ids = []
            for doc in chunks:
                if doc.id:
                    ids.append(doc.id)
                else:
                    # Criar hash baseado no caminho da fonte e conteúdo
                    # Usar source e page_content garante que o mesmo trecho do mesmo arquivo gere o mesmo ID
                    source = doc.metadata.get('source', '')
                    unique_string = f"{source}_{doc.page_content}"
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
        results = self.collection.query(
            query_texts=[query],
            n_results=k,
            include=["documents", "metadatas", "distances"]
        )
        
        documents = []
        if results and results["documents"]:
            for i in range(len(results["documents"][0])):
                doc_content = results["documents"][0][i]
                
                # Chroma might return None if no metadata was stored, ensure it's a dict
                metadata_raw = results["metadatas"][0][i] if results["metadatas"] else None
                metadata = metadata_raw if metadata_raw is not None else {}
                
                doc_id = results["ids"][0][i]
                
                # Extract distance
                distance = results["distances"][0][i] if results["distances"] else 0.0
                
                documents.append(Document(
                    page_content=doc_content,
                    metadata=metadata,
                    id=doc_id,
                    score=distance
                ))
        
        return documents

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class Document(BaseModel):
    page_content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    id: Optional[str] = None
    score: Optional[float] = None

class LLMProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, context: str) -> str:
        """Generate a response based on the prompt and context."""
        pass
    
    @abstractmethod
    def get_embeddings(self, text: str) -> List[float]:
        """Get embeddings for a given text."""
        pass

class VectorStoreProvider(ABC):
    @abstractmethod
    def add_documents(self, chunks: List[Document]) -> bool:
        """Add documents to the vector store."""
        pass
    
    @abstractmethod
    def search(self, query: str, k: int = 4) -> List[Document]:
        """Search for similar documents."""
        pass

class DocumentParser(ABC):
    @abstractmethod
    def parse(self, file_path: str) -> List[Document]:
        """Parse a file into a list of documents."""
        pass

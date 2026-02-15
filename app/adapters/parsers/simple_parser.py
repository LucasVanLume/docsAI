from typing import List
import os
from app.core.interfaces import DocumentParser, Document

class SimpleParser(DocumentParser):
    def parse(self, file_path: str) -> List[Document]:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
            
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        # Simple implementation: Entire file as one document. 
        # In a real scenario, we might want to chunk here or have a separate chunker.
        # For this architecture, let's assume one file = one document for simple parser unless chunking logic is added.
        return [Document(
            page_content=content,
            metadata={"source": file_path}
        )]

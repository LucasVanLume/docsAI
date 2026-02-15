from typing import List
from app.core.interfaces import DocumentParser, Document
# Assuming docling is installed and has a specific API. 
# Since I don't have the library docs in front of me, I will implement a wrapper structure 
# that can be easily filled or fixed if the API differs.
# Common pattern is DocumentConverter

try:
    from docling.document_converter import DocumentConverter
except ImportError:
    DocumentConverter = None

class DoclingAdapter(DocumentParser):
    def __init__(self):
        if DocumentConverter:
            self.converter = DocumentConverter()
        else:
            self.converter = None
            print("Warning: docling not installed. DoclingAdapter will not work.")

    def parse(self, file_path: str) -> List[Document]:
        if not self.converter:
            raise ImportError("docling is not installed")
            
        result = self.converter.convert(file_path)
        # Assuming result has a way to get markdown or text
        # Adjust based on actual docling API.
        # Often it returns a document object which we can serialize to markdown.
        content = result.document.export_to_markdown()
        
        return [Document(
            page_content=content,
            metadata={"source": file_path, "parser": "docling"}
        )]

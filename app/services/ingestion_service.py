import os
import re
from typing import List
from app.core.interfaces import VectorStoreProvider, Document
from app.services.factory import get_vector_provider, get_parser
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from app.services.summarization_service import SummarizationService

class IngestionService:
    def __init__(self):
        self.vector_provider = get_vector_provider()
        self.summarizer = SummarizationService()

    def ingest_directory(self, directory_path: str) -> int:
        """
        Percorre o diretório, analisa arquivos, gera sumários, aplica chunking híbrido (Markdown + Recursivo),
        extrai metadados do sprint e adiciona ao vector store.
        Retorna o número de chunks (documentos) adicionados.
        """
        total_docs = 0
        
        # 1. Configurar Semantic Splitter (Markdown)
        headers_to_split_on = [
            ("#", "Header 1"),
            ("##", "Header 2"),
            ("###", "Header 3"),
        ]
        markdown_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=headers_to_split_on)

        # 2. Configurar Safety Splitter (Recursivo)
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )
        
        for root, _, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                
                # Ignorar arquivos ocultos
                if file.startswith("."):
                    continue
                    
                try:
                    # A. Parse File
                    parser = get_parser(file_path)
                    raw_documents = parser.parse(file_path)
                    
                    # Extrair ID do Sprint do caminho
                    sprint_id = self._extract_sprint_id(file_path)
                    
                    final_chunks = []
                    
                    for raw_doc in raw_documents:
                        full_content = raw_doc.page_content
                        
                        # [NEW] B. Generate & Index Summary
                        # We treat the summary as a special "Parent" document
                        print(f"Generating summary for {file}...")
                        summary_text = self.summarizer.generate_summary(full_content)
                        
                        summary_metadata = raw_doc.metadata.copy()
                        summary_metadata.update({
                            "sprint_id": sprint_id,
                            "source": file_path,
                            "filename": file,
                            "type": "summary", # Flag to identify this doc
                            "is_parent": True
                        })
                        
                        final_chunks.append(Document(
                            page_content=f"**DOCUMENT SUMMARY**: {summary_text}",
                            metadata=summary_metadata
                        ))

                        # C. Split por Cabeçalhos Markdown
                        # Nota: split_text espera uma string, raw_doc.page_content
                        md_chunks = markdown_splitter.split_text(raw_doc.page_content)
                        
                        # D. Split Recursivo em chunks grandes
                        # text_splitter.split_documents espera uma lista de Documentos (que md_chunks já são, mas do langchain)
                        # Precisamos garantir compatibilidade ou converter se necessário.
                        # MarkdownHeaderTextSplitter retorna documentos do langchain.
                        recursive_chunks = text_splitter.split_documents(md_chunks)
                        
                        # E. Enriquecer e Injetar Contexto
                        for chunk in recursive_chunks:
                            # Extrair cabeçalhos para formar string de contexto
                            # Metadados do langchain vêm em chunk.metadata
                            header_keys = [k for k in chunk.metadata.keys() if k.startswith("Header")]
                            # Ordenar chaves pode ser importante para determinismo? O MarkdownHeaderTextSplitter preserva a ordem?
                            # Geralmente sim, pois são inseridos na ordem de parsing.
                            
                            header_values = [chunk.metadata[k] for k in header_keys]
                            header_context = " > ".join(header_values)
                            
                            # Prepend contexto ao conteúdo
                            if header_context:
                                enriched_content = f"Contexto: {header_context}\nConteúdo: {chunk.page_content}"
                            else:
                                enriched_content = chunk.page_content
                                
                            # Merge de Metadados
                            # Copiar metadados do documento original (parsed)
                            final_metadata = raw_doc.metadata.copy()
                            # Atualizar com metadados do chunk (cabeçalhos)
                            final_metadata.update(chunk.metadata)
                            
                            # Adicionar metadados do sistema
                            final_metadata["sprint_id"] = sprint_id
                            final_metadata["source"] = file_path
                            final_metadata["filename"] = file
                            final_metadata["type"] = "chunk" # Flag for standard chunks
                            
                            # Converter para nosso modelo de Documento interno
                            final_chunks.append(Document(
                                page_content=enriched_content,
                                metadata=final_metadata
                            ))
                            
                    # F. Salvar no Vector Store
                    if final_chunks:
                        if self.vector_provider.add_documents(final_chunks):
                            total_docs += len(final_chunks)
                            print(f"Ingested {file} (Sprint {sprint_id}) - {len(final_chunks)} chunks (incl. summary)")
                        
                except Exception as e:
                    print(f"Failed to ingest {file_path}: {e}")
                    
        return total_docs

    def _extract_sprint_id(self, file_path: str) -> int:
        """
        Extrai o número do sprint do caminho como '.../Sprint 10/...'.
        Retorna 0 se não encontrar.
        """
        # Regex para 'Sprint <número>' ou 'Sprint<número>' ou 'sprint_<número>'
        match = re.search(r"Sprint\s*(\d+)", file_path, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return 0

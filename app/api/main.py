from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from app.services.ingestion_service import IngestionService
from app.services.rag_service import RAGService
from app.core.config import settings

app = FastAPI(title=settings.APP_NAME)

class IngestRequest(BaseModel):
    directory_path: str

class ChatRequest(BaseModel):
    question: str

@app.post(f"{settings.API_V1_STR}/ingest")
def ingest_documents(request: IngestRequest):
    service = IngestionService()
    try:
        count = service.ingest_directory(request.directory_path)
        return {"message": f"Successfully ingested {count} documents", "count": count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post(f"{settings.API_V1_STR}/chat")
def chat(request: ChatRequest):
    service = RAGService()
    try:
        result = service.query(request.question)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

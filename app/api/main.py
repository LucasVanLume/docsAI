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

from app.services.intent_service import IntentService, IntentType
from app.core.cache import get_cached_response, set_cached_response
import random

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

from typing import List
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from app.core.interfaces import LLMProvider
from app.core.config import settings

class OpenAIAdapter(LLMProvider):
    def __init__(self):
        self.client = ChatOpenAI(api_key=settings.OPENAI_API_KEY, model="gpt-4o-mini")
        self.embeddings = OpenAIEmbeddings(api_key=settings.OPENAI_API_KEY)

    def generate(self, prompt: str, context: str) -> str:
        messages = [
            ("system", "You are a helpful assistant. Use the following context to answer the user's question."),
            ("user", f"Context:\n{context}\n\nQuestion: {prompt}")
        ]
        response = self.client.invoke(messages)
        return response.content

    def get_embeddings(self, text: str) -> List[float]:
        return self.embeddings.embed_query(text)

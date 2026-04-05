from enum import Enum
from pydantic_settings import BaseSettings, SettingsConfigDict

class LLMProvider(str, Enum):
    OLLAMA = "ollama"
    OPENAI = "openai"
    FAKE = "fake"

class VectorProvider(str, Enum):
    CHROMA = "chroma"
    POSTGRES = "postgres"

class Settings(BaseSettings):
    APP_NAME: str = "DocsAI"
    API_V1_STR: str = "/api/v1"
    
    # LLM Settings
    LLM_PROVIDER: LLMProvider = LLMProvider.OLLAMA
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_LLM_MODEL: str = "llama3.2"
    OLLAMA_EMBED_MODEL: str = "mxbai-embed-large"
    OPENAI_API_KEY: str | None = None
    
    # Vector Store Settings
    VECTOR_PROVIDER: VectorProvider = VectorProvider.CHROMA
    CHROMA_DB_PATH: str = "./db"
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()

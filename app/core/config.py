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
    OLLAMA_HOST: str = "http://100.122.128.98:11434"
    OPENAI_API_KEY: str | None = None
    
    # Vector Store Settings
    VECTOR_PROVIDER: VectorProvider = VectorProvider.CHROMA
    CHROMA_DB_PATH: str = "./db"
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict

# Must match the vector size of the model. Changing it requires a new migration.
EMBEDDING_DIMENSIONS = 768

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "RAG Platform"
    database_url: str = "postgresql+asyncpg://rag:rag@localhost:5432/rag"
    redis_url: str = "redis://localhost:6379/0"
    ollama_base_url: str = "http://localhost:11434"

    secret_key: str = "change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    storage_dir: str = "storage"
    max_upload_mb: int = 20
    embedding_model: str = "nomic-embed-text"

settings = Settings()
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@192.168.68.114:5432/ram"
    REDIS_URL: str = "redis://192.168.68.114:6379/0"
    RICK_API_BASE: str = "https://rickandmortyapi.com/api"
    CACHE_TTL_SECONDS: int = 30
    FETCH_PAGE_SIZE: int = 20
    MAX_RETRIES: int = 5
    RETRY_BACKOFF_SECONDS: float = 0.5
    RATE_LIMIT: int = 100         
    RATE_LIMIT_WINDOW_SECONDS: int = 60  
    HEALTH_RICK_API: bool = False  


settings = Settings()


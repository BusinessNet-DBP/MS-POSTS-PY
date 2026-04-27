from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://admin:admin@postgres:5432/businessnet"
    SECRET_KEY: str = "supersecretkey"
    ALGORITHM: str = "HS256"
    UPLOAD_DIR: str = "uploads"

    class Config:
        env_file = ".env"

settings = Settings()
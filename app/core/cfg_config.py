from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
import os

# Absolute path to .env
env_file_path = Path(__file__).resolve().parent.parent.parent / ".env"
print(f"DEBUG: env_file_path exists: {env_file_path.exists()}")
print(f"DEBUG: env_file_path: {env_file_path}")

# Load .env manually
if env_file_path.exists():
    print(f"DEBUG: Reading .env...")
    with open(env_file_path) as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                print(f"DEBUG: {line.strip()}")

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(env_file_path),
        env_file_encoding='utf-8',
        case_sensitive=True,
        extra="ignore"
    )
    
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    PORTAL_BACKEND_URL: str = "http://localhost:8000"
    PORT: int = 8001

settings = Settings()
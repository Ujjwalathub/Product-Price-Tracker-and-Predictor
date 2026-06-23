"""
Configuration management for the FastAPI backend
"""

from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables
    """
    
    # API Configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    DEBUG: bool = True
    
    # CORS Configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",  # React dev server
        "http://localhost:5173",  # Vite dev server
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    
    # Redis Configuration
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_ENABLED: bool = True  # Set to False to disable caching
    
    # ML Models Configuration
    MODEL_PATH: str = os.path.join(os.path.dirname(__file__), "..", "ml_pipeline", "models")
    
    # Data Configuration
    DATA_PATH: str = os.path.join(os.path.dirname(__file__), "..", "ml_pipeline", "data")
    
    # Model-to-Symbol Mapping
    MODEL_MAPPING: dict = {
        "GC=F": "gold_lstm.h5",
        "SI=F": "silver_lstm.h5",
        "CL=F": "oil_lstm.h5",
        "NG=F": "natgas_lstm.h5",
        "RB=F": "petrol_lstm.h5",
    }
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()

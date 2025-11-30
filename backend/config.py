from pathlib import Path
from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    # API Configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-pro-preview"
    
    # Retry Configuration
    max_latex_retries: int = 3
    
    # File Paths
    base_dir: Path = Path(__file__).parent
    prompts_dir: Path = base_dir / "prompts"
    output_dir: Path = base_dir / "output"
    
    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    
    # PDF Generation Settings
    cover_letter_font: str = "Helvetica"
    cover_letter_font_size: int = 11
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()

# Ensure output directory exists
settings.output_dir.mkdir(parents=True, exist_ok=True)

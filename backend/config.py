from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional
import os
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

class Settings(BaseSettings):
    # API Configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-pro-preview"  # Gemini 3 Pro (recommended)
    
    # Gemini Generation Parameters
    gemini_temperature: Optional[float] = None  # None = use model default (usually 1.0)
    gemini_top_k: Optional[int] = None          # None = use model default (usually 40)
    gemini_top_p: Optional[float] = None        # None = use model default (usually 0.95)
    gemini_max_output_tokens: Optional[int] = None  # None = use model default
    gemini_thinking_level: str = "high"          # "low" or "high" for Gemini 3 Pro
    
    # Google Search Grounding
    gemini_enable_search: bool = False          # Enable Google Search grounding
    
    # Retry Configuration
    max_latex_retries: int = 3
    
    # File Paths
    base_dir: Path = Path(__file__).parent
    prompts_dir: Path = base_dir / "prompts"
    output_dir: Path = base_dir / "output"
    logs_dir: Path = base_dir / "logs"
    responses_dir: Path = base_dir / "responses"
    
    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    
    # PDF Generation Settings
    cover_letter_font: str = "Helvetica"
    cover_letter_font_size: int = 11
    
    # Logging Configuration
    log_level: str = "INFO"
    log_max_bytes: int = 10 * 1024 * 1024  # 10MB
    log_backup_count: int = 5
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()

# Ensure directories exist
settings.output_dir.mkdir(parents=True, exist_ok=True)
settings.logs_dir.mkdir(parents=True, exist_ok=True)
settings.responses_dir.mkdir(parents=True, exist_ok=True)


def setup_logging():
    """Configure logging to both file and console."""
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    simple_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.log_level.upper()))
    
    # Clear existing handlers
    root_logger.handlers = []
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(simple_formatter)
    root_logger.addHandler(console_handler)
    
    # Main log file handler (rotating)
    main_log_file = settings.logs_dir / "app.log"
    file_handler = RotatingFileHandler(
        main_log_file,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(file_handler)
    
    # Error log file handler (separate file for errors)
    error_log_file = settings.logs_dir / "error.log"
    error_handler = RotatingFileHandler(
        error_log_file,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(error_handler)
    
    # Task-specific log file (for task processing details)
    task_log_file = settings.logs_dir / "tasks.log"
    task_handler = RotatingFileHandler(
        task_log_file,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding='utf-8'
    )
    task_handler.setLevel(logging.INFO)
    task_handler.setFormatter(detailed_formatter)
    
    # Add task handler to specific loggers
    task_logger = logging.getLogger('services.task_manager')
    task_logger.addHandler(task_handler)
    
    gemini_logger = logging.getLogger('services.gemini_client')
    gemini_logger.addHandler(task_handler)
    
    return root_logger


# Initialize logging
logger = setup_logging()
logger.info(f"Logging initialized. Logs directory: {settings.logs_dir}")

"""
Settings Manager Service
Handles loading, saving, and managing application settings.
Settings are persisted to a JSON file and can be modified via the UI.
"""
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class AppSettings(BaseModel):
    """Application settings model."""
    # Gemini API Settings
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-pro-preview"
    gemini_temperature: Optional[float] = None
    gemini_top_k: Optional[int] = None
    gemini_top_p: Optional[float] = None
    gemini_max_output_tokens: Optional[int] = None
    gemini_thinking_level: str = "high"
    gemini_enable_search: bool = False

    # Page Length Validation
    enforce_resume_one_page: bool = True
    enforce_cover_letter_one_page: bool = True
    max_page_retry_attempts: int = 3

    # Generation Settings
    generate_cover_letter: bool = True
    max_latex_retries: int = 3
    default_template_id: str = "classic"


class SettingsManager:
    """Manages application settings with persistence."""

    def __init__(self, settings_file: Path = None):
        if settings_file is None:
            settings_file = Path(__file__).parent.parent / "settings.json"

        self.settings_file = settings_file
        self._settings: Optional[AppSettings] = None
        self._load_settings()

    def _load_settings(self) -> None:
        """Load settings from file or create defaults."""
        if self.settings_file.exists():
            try:
                with open(self.settings_file, 'r') as f:
                    data = json.load(f)
                self._settings = AppSettings(**data)
                logger.info(f"Loaded settings from {self.settings_file}")
            except Exception as e:
                logger.warning(f"Failed to load settings: {e}. Using defaults.")
                self._settings = AppSettings()
        else:
            logger.info("No settings file found. Using defaults.")
            self._settings = AppSettings()
            self._save_settings()

    def _save_settings(self) -> None:
        """Save current settings to file."""
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(self._settings.model_dump(), f, indent=2)
            logger.info(f"Saved settings to {self.settings_file}")
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
            raise

    @property
    def settings(self) -> AppSettings:
        """Get current settings."""
        return self._settings

    def get_all(self, mask_api_key: bool = True) -> Dict[str, Any]:
        """Get all settings as a dictionary, optionally masking the API key."""
        data = self._settings.model_dump()
        if mask_api_key and data.get("gemini_api_key"):
            key = data["gemini_api_key"]
            if len(key) > 8:
                data["gemini_api_key"] = key[:4] + "..." + key[-4:]
            else:
                data["gemini_api_key"] = "****"
        return data

    def update(self, updates: Dict[str, Any]) -> AppSettings:
        """Update settings with new values."""
        current = self._settings.model_dump()

        for key, value in updates.items():
            if key in current:
                # If API key is a masked value, skip the update
                if key == "gemini_api_key" and value and "..." in value:
                    continue
                current[key] = value
                logger.debug(f"Updated setting: {key}")

        self._settings = AppSettings(**current)
        self._save_settings()

        return self._settings

    def get(self, key: str, default: Any = None) -> Any:
        """Get a specific setting value."""
        return getattr(self._settings, key, default)

    def reset_to_defaults(self) -> AppSettings:
        """Reset all settings to defaults (preserving API key)."""
        api_key = self._settings.gemini_api_key
        self._settings = AppSettings(gemini_api_key=api_key)
        self._save_settings()
        logger.info("Reset settings to defaults (preserved API key)")
        return self._settings


# Global settings manager instance
_settings_manager: Optional[SettingsManager] = None


def get_settings_manager() -> SettingsManager:
    """Get the global settings manager instance."""
    global _settings_manager
    if _settings_manager is None:
        _settings_manager = SettingsManager()
    return _settings_manager

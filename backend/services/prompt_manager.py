"""
Prompt Manager Service
Handles loading, saving, and template substitution for prompts.
"""
import logging
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class PromptManager:
    """Manages prompt templates with file persistence and template substitution."""
    
    # Define the 4 prompt files
    PROMPT_FILES = {
        "resume_prompt": "Resume_prompts.txt",
        "cover_letter_prompt": "Cover_letter_prompt.txt",
        "user_information": "User_information_prompts.txt",
        "resume_format": "Resume_format_prompts.txt"
    }
    
    def __init__(self, prompts_dir: Path = None):
        """
        Initialize the prompt manager.
        
        Args:
            prompts_dir: Directory containing prompt files
        """
        if prompts_dir is None:
            prompts_dir = Path(__file__).parent.parent / "prompts"
        
        self.prompts_dir = prompts_dir
        self._cache: Dict[str, str] = {}
        self._load_all_prompts()
    
    def _load_all_prompts(self) -> None:
        """Load all prompts from files into cache."""
        for prompt_key, filename in self.PROMPT_FILES.items():
            filepath = self.prompts_dir / filename
            if filepath.exists():
                try:
                    self._cache[prompt_key] = filepath.read_text(encoding='utf-8')
                    logger.info(f"Loaded prompt: {prompt_key} from {filename}")
                except Exception as e:
                    logger.error(f"Failed to load prompt {prompt_key}: {e}")
                    self._cache[prompt_key] = ""
            else:
                logger.warning(f"Prompt file not found: {filepath}")
                self._cache[prompt_key] = ""
    
    def get_prompt(self, prompt_key: str) -> str:
        """
        Get a prompt by key.
        
        Args:
            prompt_key: Key of the prompt (resume_prompt, cover_letter_prompt, etc.)
            
        Returns:
            Prompt content
        """
        return self._cache.get(prompt_key, "")
    
    def get_all_prompts(self) -> Dict[str, str]:
        """Get all prompts as a dictionary."""
        return self._cache.copy()
    
    def update_prompt(self, prompt_key: str, content: str) -> bool:
        """
        Update a prompt and save to file.
        
        Args:
            prompt_key: Key of the prompt to update
            content: New content
            
        Returns:
            True if successful, False otherwise
        """
        if prompt_key not in self.PROMPT_FILES:
            logger.error(f"Invalid prompt key: {prompt_key}")
            return False
        
        filename = self.PROMPT_FILES[prompt_key]
        filepath = self.prompts_dir / filename
        
        try:
            filepath.write_text(content, encoding='utf-8')
            self._cache[prompt_key] = content
            logger.info(f"Updated prompt: {prompt_key}")
            return True
        except Exception as e:
            logger.error(f"Failed to save prompt {prompt_key}: {e}")
            return False
    
    def get_resume_prompt_with_substitutions(self, job_description: str) -> str:
        """
        Get the resume prompt with all template substitutions applied.
        
        Substitutes:
        - {{user_information}} -> content from User_information_prompts.txt
        - {{latex_template}} -> content from Resume_format_prompts.txt
        - {{JOB_DESCRIPTION}} -> provided job description
        
        Args:
            job_description: The job description to insert
            
        Returns:
            Fully substituted prompt
        """
        prompt = self.get_prompt("resume_prompt")
        user_info = self.get_prompt("user_information")
        latex_template = self.get_prompt("resume_format")
        
        # Perform substitutions
        prompt = prompt.replace("{{user_information}}", user_info)
        prompt = prompt.replace("{{latex_template}}", latex_template)
        prompt = prompt.replace("{{JOB_DESCRIPTION}}", job_description)
        
        logger.debug("Applied template substitutions to resume prompt")
        return prompt
    
    def get_cover_letter_prompt_with_substitutions(
        self, 
        resume_content: str, 
        job_description: str
    ) -> str:
        """
        Get the cover letter prompt with all template substitutions applied.
        
        Substitutes:
        - {{RESUME_CONTENT}} -> provided resume content
        - {{JOB_DESCRIPTION}} -> provided job description
        
        Args:
            resume_content: The resume content to insert
            job_description: The job description to insert
            
        Returns:
            Fully substituted prompt
        """
        prompt = self.get_prompt("cover_letter_prompt")
        
        # Perform substitutions
        prompt = prompt.replace("{{RESUME_CONTENT}}", resume_content)
        prompt = prompt.replace("{{JOB_DESCRIPTION}}", job_description)
        
        logger.debug("Applied template substitutions to cover letter prompt")
        return prompt
    
    def reload_prompts(self) -> None:
        """Reload all prompts from files."""
        self._cache.clear()
        self._load_all_prompts()
        logger.info("Reloaded all prompts")


# Global prompt manager instance
_prompt_manager: Optional[PromptManager] = None


def get_prompt_manager() -> PromptManager:
    """Get the global prompt manager instance."""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager

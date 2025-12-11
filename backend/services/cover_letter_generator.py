from pathlib import Path
from typing import TYPE_CHECKING
import logging
import re

if TYPE_CHECKING:
    from .gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class CoverLetterGenerator:
    def __init__(self, prompt_path: Path, client: "GeminiClient"):
        self.prompt_template = prompt_path.read_text(encoding="utf-8")
        self.client = client
        logger.info(f"CoverLetterGenerator initialized with prompt: {prompt_path}")

    async def generate(self, resume_text: str, job_description: str,
                       task_id: str = None, task_number: int = None) -> str:
        """Generate cover letter based on resume and job description."""
        logger.info(f"Starting cover letter generation for task {task_number}")
        logger.debug(f"Resume text length: {len(resume_text)} characters")
        logger.debug(f"Job description length: {len(job_description)} characters")
        
        full_prompt = self.prompt_template.replace(
            "{{RESUME_CONTENT}}", resume_text
        ).replace("{{JOB_DESCRIPTION}}", job_description)

        response = await self.client.generate_cover_letter(
            full_prompt,
            task_id=task_id,
            task_number=task_number
        )

        # Clean up any markdown formatting that might be present
        # but preserve the exact formatting (headers, paragraphs, sign-off)
        cleaned_text = self._clean_text(response)
        logger.info(f"Cover letter generated, length: {len(cleaned_text)} characters")
        return cleaned_text

    def _clean_text(self, text: str) -> str:
        """
        Remove markdown code blocks if present but preserve exact formatting.
        Headers, paragraphs, and sign-off should be kept as-is.
        """
        text = text.strip()

        # Remove code blocks wrapper only
        if text.startswith("```") and text.endswith("```"):
            # Remove opening ``` (and optional language identifier)
            text = re.sub(r"^```\w*\n?", "", text)
            # Remove closing ```
            text = re.sub(r"\n?```$", "", text)
            text = text.strip()

        # Remove any leading/trailing markdown artifacts
        # but preserve internal formatting
        lines = text.split("\n")
        
        # Remove empty lines at start and end only
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()

        return "\n".join(lines)

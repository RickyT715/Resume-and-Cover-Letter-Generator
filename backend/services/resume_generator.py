import re
from pathlib import Path
from typing import TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from .gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class ResumeGenerator:
    def __init__(self, prompt_path: Path, client: "GeminiClient"):
        self.prompt_template = prompt_path.read_text(encoding="utf-8")
        self.client = client

    async def generate(self, job_description: str) -> str:
        """Generate LaTeX resume for given job description."""
        # Replace placeholder
        full_prompt = self.prompt_template.replace(
            "{{JOB_DESCRIPTION}}", job_description
        )

        # Get response from Gemini
        response = await self.client.generate_resume(full_prompt)

        # Extract LaTeX code (remove markdown code blocks if present)
        latex_code = self._extract_latex(response)
        return latex_code

    async def generate_with_error_feedback(
        self, job_description: str, error_log: str, previous_latex: str
    ) -> str:
        """Generate LaTeX resume with error feedback from failed compilation."""
        full_prompt = self.prompt_template.replace(
            "{{JOB_DESCRIPTION}}", job_description
        )

        response = await self.client.generate_resume_with_error_feedback(
            full_prompt, error_log, previous_latex
        )

        latex_code = self._extract_latex(response)
        return latex_code

    def _extract_latex(self, response: str) -> str:
        """Extract LaTeX code from response, handling markdown code blocks."""
        # Pattern to match ```latex ... ``` or ``` ... ```
        pattern = r"```(?:latex)?\s*(.*?)```"
        match = re.search(pattern, response, re.DOTALL)

        if match:
            return match.group(1).strip()

        # If no code block, assume entire response is LaTeX
        # But validate it starts with \documentclass
        if "\\documentclass" in response:
            # Find the start of the LaTeX document
            start_idx = response.find("\\documentclass")
            # Find the end (last \end{document})
            end_idx = response.rfind("\\end{document}")
            if end_idx != -1:
                return response[start_idx : end_idx + len("\\end{document}")].strip()
            return response[start_idx:].strip()

        raise ValueError("Response does not contain valid LaTeX code")

from google import genai
from google.genai import types
from config import settings
import logging
import asyncio

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self):
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = settings.gemini_model
        logger.info(f"Initialized Gemini client with model: {self.model}")

    async def generate(self, prompt: str, thinking_level: str = "high") -> str:
        """
        Send prompt to Gemini 3 and return response text.
        
        Args:
            prompt: The prompt to send
            thinking_level: "low" for fast responses, "high" for deep reasoning
        
        Returns:
            Generated text response
        """
        try:
            # Configure thinking level for Gemini 3
            config = types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(
                    thinking_level=thinking_level
                ),
                # Keep temperature at 1.0 (default) for Gemini 3
                # as recommended by Google
            )

            # Run the synchronous API call in a thread pool
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config
                )
            )

            return response.text

        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise

    async def generate_resume(self, prompt: str) -> str:
        """Generate resume with high thinking level for complex formatting."""
        return await self.generate(prompt, thinking_level="high")

    async def generate_cover_letter(self, prompt: str) -> str:
        """Generate cover letter with high thinking level for quality writing."""
        return await self.generate(prompt, thinking_level="high")

    async def generate_resume_with_error_feedback(
        self, prompt: str, error_log: str, previous_latex: str
    ) -> str:
        """
        Generate resume with error feedback from failed compilation.
        
        Args:
            prompt: Original prompt
            error_log: LaTeX compilation error log
            previous_latex: The LaTeX code that failed to compile
        
        Returns:
            Corrected LaTeX code
        """
        error_feedback_prompt = f"""{prompt}

IMPORTANT: The previous LaTeX generation failed to compile. Please fix the errors and generate valid LaTeX.

Previous LaTeX code that failed:
```latex
{previous_latex[:3000]}  # Truncate if too long
```

Compilation error:
```
{error_log[:2000]}  # Truncate if too long
```

Please generate corrected LaTeX code that will compile successfully. Focus on:
1. Fixing any syntax errors
2. Ensuring all packages are properly used
3. Matching all begin/end environments
4. Escaping special characters properly (%, &, $, #, _, etc.)
"""
        return await self.generate(error_feedback_prompt, thinking_level="high")

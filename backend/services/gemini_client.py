from google import genai
from google.genai import types
from config import settings
from services.settings_manager import get_settings_manager
import logging
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self):
        """Initialize client. Settings are read dynamically for each request."""
        self.settings_manager = get_settings_manager()
        self._client = None
        self._current_api_key = None
        logger.info("GeminiClient initialized (settings read dynamically per request)")
    
    def _get_client(self):
        """Get or create the Gemini client, recreating if API key changed."""
        api_key = self.settings_manager.get('gemini_api_key') or settings.gemini_api_key
        if not api_key:
            raise ValueError("GEMINI_API_KEY not set. Configure it in Settings or .env file.")
        
        # Recreate client if API key changed
        if self._client is None or self._current_api_key != api_key:
            self._client = genai.Client(api_key=api_key)
            self._current_api_key = api_key
            logger.info("Created new Gemini client")
        
        return self._client
    
    @property
    def model(self):
        """Get current model from settings."""
        return self.settings_manager.get('gemini_model') or settings.gemini_model
    
    @property
    def default_temperature(self):
        return self.settings_manager.get('gemini_temperature')
    
    @property
    def default_top_k(self):
        return self.settings_manager.get('gemini_top_k')
    
    @property
    def default_top_p(self):
        return self.settings_manager.get('gemini_top_p')
    
    @property
    def default_max_output_tokens(self):
        return self.settings_manager.get('gemini_max_output_tokens')
    
    @property
    def default_thinking_level(self):
        return self.settings_manager.get('gemini_thinking_level') or 'high'
    
    @property
    def default_enable_search(self):
        return self.settings_manager.get('gemini_enable_search') or False

    def _save_response(self, task_id: str, task_number: int, response_type: str, 
                       prompt: str, response: str, grounding_metadata: dict = None) -> Path:
        """
        Save Gemini API response to a timestamped text file.
        
        Args:
            task_id: Unique task identifier
            task_number: Task number for easy identification
            response_type: Type of response (resume, cover_letter, resume_retry)
            prompt: The prompt sent to Gemini
            response: The response received from Gemini
            grounding_metadata: Optional grounding metadata from search
        
        Returns:
            Path to the saved file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"task_{task_number}_{response_type}_{timestamp}.txt"
        filepath = settings.responses_dir / filename
        
        grounding_section = ""
        if grounding_metadata:
            grounding_section = f"""
{'='*80}
GROUNDING METADATA (Google Search)
{'='*80}

Search Queries: {grounding_metadata.get('web_search_queries', [])}

Sources:
{self._format_grounding_chunks(grounding_metadata.get('grounding_chunks', []))}
"""
        
        content = f"""{'='*80}
GEMINI API RESPONSE LOG
{'='*80}

Task ID: {task_id}
Task Number: {task_number}
Response Type: {response_type}
Timestamp: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
Model: {self.model}

Generation Parameters:
  - Temperature: {self.default_temperature or 'default'}
  - Top-K: {self.default_top_k or 'default'}
  - Top-P: {self.default_top_p or 'default'}
  - Thinking Level: {self.default_thinking_level}
  - Search Grounding: {'enabled' if self.default_enable_search else 'disabled'}

{'='*80}
PROMPT
{'='*80}

{prompt}

{'='*80}
RESPONSE
{'='*80}

{response}
{grounding_section}
{'='*80}
END OF LOG
{'='*80}
"""
        
        try:
            filepath.write_text(content, encoding='utf-8')
            logger.info(f"Saved Gemini response to: {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to save Gemini response: {e}")
            return None

    def _format_grounding_chunks(self, chunks: list) -> str:
        """Format grounding chunks for logging."""
        if not chunks:
            return "  None"
        
        formatted = []
        for i, chunk in enumerate(chunks, 1):
            if hasattr(chunk, 'web'):
                formatted.append(f"  {i}. {chunk.web.title}: {chunk.web.uri}")
            elif isinstance(chunk, dict) and 'web' in chunk:
                formatted.append(f"  {i}. {chunk['web'].get('title', 'N/A')}: {chunk['web'].get('uri', 'N/A')}")
        
        return "\n".join(formatted) if formatted else "  None"

    def _build_config(
        self, 
        thinking_level: Optional[str] = None,
        enable_search: Optional[bool] = None,
        temperature: Optional[float] = None,
        top_k: Optional[int] = None,
        top_p: Optional[float] = None,
        max_output_tokens: Optional[int] = None
    ) -> types.GenerateContentConfig:
        """
        Build generation config with all parameters.
        
        Args:
            thinking_level: Override default thinking level ("low", "high")
            enable_search: Override default search grounding setting
            temperature: Override default temperature (0.0 - 2.0)
            top_k: Override default top_k (1 - 100)
            top_p: Override default top_p (0.0 - 1.0)
            max_output_tokens: Override default max output tokens
        
        Returns:
            GenerateContentConfig object
        """
        # Use provided values or fall back to defaults
        thinking = thinking_level or self.default_thinking_level
        search = enable_search if enable_search is not None else self.default_enable_search
        temp = temperature if temperature is not None else self.default_temperature
        k = top_k if top_k is not None else self.default_top_k
        p = top_p if top_p is not None else self.default_top_p
        max_tokens = max_output_tokens if max_output_tokens is not None else self.default_max_output_tokens
        
        # Build config dictionary
        config_kwargs = {}
        
        # Add thinking config for Gemini 3 Pro
        # Gemini 3 Pro uses thinking_level with enum values: types.ThinkingLevel.LOW or types.ThinkingLevel.HIGH
        # Gemini 3 Pro cannot have thinking turned off - it always uses thinking
        if 'gemini-3' in self.model.lower():
            # Map string to enum value
            if thinking and thinking.lower() == "low":
                thinking_enum = types.ThinkingLevel.LOW
            else:
                # Default to HIGH for Gemini 3 Pro (recommended for complex tasks)
                thinking_enum = types.ThinkingLevel.HIGH
            
            config_kwargs['thinking_config'] = types.ThinkingConfig(
                thinking_level=thinking_enum
            )
            logger.debug(f"Thinking level '{thinking_enum}' enabled for Gemini 3 Pro")
        
        # Add tools (Google Search)
        if search:
            config_kwargs['tools'] = [
                types.Tool(google_search=types.GoogleSearch())
            ]
            logger.debug("Google Search grounding enabled")
        
        # Add generation parameters (only if explicitly set)
        if temp is not None:
            config_kwargs['temperature'] = temp
        if k is not None:
            config_kwargs['top_k'] = k
        if p is not None:
            config_kwargs['top_p'] = p
        if max_tokens is not None:
            config_kwargs['max_output_tokens'] = max_tokens
        
        return types.GenerateContentConfig(**config_kwargs)

    def _extract_grounding_metadata(self, response) -> Optional[dict]:
        """Extract grounding metadata from response if available."""
        try:
            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                if hasattr(candidate, 'grounding_metadata') and candidate.grounding_metadata:
                    metadata = candidate.grounding_metadata
                    return {
                        'web_search_queries': getattr(metadata, 'web_search_queries', []),
                        'grounding_chunks': getattr(metadata, 'grounding_chunks', []),
                        'search_entry_point': getattr(metadata, 'search_entry_point', None)
                    }
        except Exception as e:
            logger.debug(f"Could not extract grounding metadata: {e}")
        return None

    async def generate(
        self, 
        prompt: str, 
        thinking_level: Optional[str] = None,
        enable_search: Optional[bool] = None,
        temperature: Optional[float] = None,
        top_k: Optional[int] = None,
        top_p: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        task_id: str = None, 
        task_number: int = None,
        response_type: str = "general"
    ) -> str:
        """
        Send prompt to Gemini and return response text.
        
        Args:
            prompt: The prompt to send
            thinking_level: "none", "low", "medium", or "high" (default from config)
            enable_search: Enable Google Search grounding (default from config)
            temperature: Temperature for generation (default from config)
            top_k: Top-K sampling (default from config)
            top_p: Top-P (nucleus) sampling (default from config)
            max_output_tokens: Maximum output tokens (default from config)
            task_id: Optional task ID for logging
            task_number: Optional task number for logging
            response_type: Type of response for file naming
        
        Returns:
            Generated text response
        """
        effective_thinking = thinking_level or self.default_thinking_level
        effective_search = enable_search if enable_search is not None else self.default_enable_search
        
        logger.info(f"Sending request to Gemini API (model={self.model}, thinking_level={effective_thinking}, search={effective_search})")
        logger.debug(f"Prompt length: {len(prompt)} characters")
        
        try:
            # Get client (creates new one if API key changed)
            client = self._get_client()
            
            # Build configuration
            config = self._build_config(
                thinking_level=thinking_level,
                enable_search=enable_search,
                temperature=temperature,
                top_k=top_k,
                top_p=top_p,
                max_output_tokens=max_output_tokens
            )

            # Run the synchronous API call in a thread pool
            loop = asyncio.get_running_loop()
            start_time = datetime.now()
            
            current_model = self.model  # Capture current model for lambda
            response = await loop.run_in_executor(
                None,
                lambda: client.models.generate_content(
                    model=current_model,
                    contents=prompt,
                    config=config
                )
            )
            
            elapsed_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"Gemini API response received in {elapsed_time:.2f} seconds")
            logger.debug(f"Response length: {len(response.text)} characters")
            
            # Extract grounding metadata if search was enabled
            grounding_metadata = None
            if effective_search:
                grounding_metadata = self._extract_grounding_metadata(response)
                if grounding_metadata and grounding_metadata.get('web_search_queries'):
                    logger.info(f"Search queries used: {grounding_metadata['web_search_queries']}")
            
            # Save response to file if task info provided
            if task_id and task_number:
                self._save_response(
                    task_id=task_id,
                    task_number=task_number,
                    response_type=response_type,
                    prompt=prompt,
                    response=response.text,
                    grounding_metadata=grounding_metadata
                )
            
            return response.text

        except Exception as e:
            logger.error(f"Gemini API error: {e}", exc_info=True)
            raise

    async def generate_resume(self, prompt: str, task_id: str = None, 
                              task_number: int = None) -> str:
        """Generate resume with high thinking level for complex formatting."""
        logger.info(f"Generating resume for task {task_number}")
        return await self.generate(
            prompt, 
            thinking_level="high",
            enable_search=False,  # Don't use search for resume generation
            task_id=task_id,
            task_number=task_number,
            response_type="resume"
        )

    async def generate_cover_letter(self, prompt: str, task_id: str = None,
                                     task_number: int = None) -> str:
        """Generate cover letter with high thinking level for quality writing."""
        logger.info(f"Generating cover letter for task {task_number}")
        # Use default search setting for cover letters (could benefit from company research)
        return await self.generate(
            prompt, 
            thinking_level="high",
            task_id=task_id,
            task_number=task_number,
            response_type="cover_letter"
        )

    async def generate_question_answer(self, prompt: str, task_id: str = None,
                                        task_number: int = None,
                                        question_id: str = None) -> str:
        """Generate an answer to an application question with low thinking level."""
        logger.info(f"Generating question answer for task {task_number}, question {question_id}")
        return await self.generate(
            prompt,
            thinking_level="low",
            enable_search=False,
            task_id=task_id,
            task_number=task_number,
            response_type=f"question_{question_id}"
        )

    async def generate_resume_with_error_feedback(
        self, prompt: str, error_log: str, previous_latex: str,
        task_id: str = None, task_number: int = None, attempt: int = 1
    ) -> str:
        """
        Generate resume with error feedback from failed compilation.
        
        Args:
            prompt: Original prompt
            error_log: LaTeX compilation error log
            previous_latex: The LaTeX code that failed to compile
            task_id: Task ID for logging
            task_number: Task number for logging
            attempt: Current retry attempt number
        
        Returns:
            Corrected LaTeX code
        """
        logger.info(f"Regenerating resume with error feedback for task {task_number} (attempt {attempt})")
        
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
        return await self.generate(
            error_feedback_prompt, 
            thinking_level="high",
            enable_search=False,  # Don't use search for error correction
            task_id=task_id,
            task_number=task_number,
            response_type=f"resume_retry_attempt_{attempt}"
        )

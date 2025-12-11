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
        logger.info(f"ResumeGenerator initialized with prompt: {prompt_path}")

    async def generate(self, job_description: str, task_id: str = None, 
                       task_number: int = None) -> str:
        """Generate LaTeX resume for given job description."""
        logger.info(f"Starting resume generation for task {task_number}")
        logger.debug(f"Job description length: {len(job_description)} characters")
        
        # Replace placeholder
        full_prompt = self.prompt_template.replace(
            "{{JOB_DESCRIPTION}}", job_description
        )

        # Get response from Gemini
        response = await self.client.generate_resume(
            full_prompt, 
            task_id=task_id, 
            task_number=task_number
        )

        # Extract LaTeX code (remove markdown code blocks if present)
        latex_code = self._extract_latex(response)
        
        # Apply post-processing fixes
        latex_code = self._post_process_latex(latex_code)
        
        logger.info(f"Resume LaTeX extracted and processed, length: {len(latex_code)} characters")
        return latex_code

    async def generate_with_error_feedback(
        self, job_description: str, error_log: str, previous_latex: str,
        task_id: str = None, task_number: int = None, attempt: int = 1
    ) -> str:
        """Generate LaTeX resume with error feedback from failed compilation."""
        logger.info(f"Regenerating resume with error feedback for task {task_number} (attempt {attempt})")
        
        full_prompt = self.prompt_template.replace(
            "{{JOB_DESCRIPTION}}", job_description
        )

        response = await self.client.generate_resume_with_error_feedback(
            full_prompt, error_log, previous_latex,
            task_id=task_id, task_number=task_number, attempt=attempt
        )

        latex_code = self._extract_latex(response)
        
        # Apply post-processing fixes
        latex_code = self._post_process_latex(latex_code)
        
        logger.info(f"Retry resume LaTeX extracted and processed, length: {len(latex_code)} characters")
        return latex_code

    def _extract_latex(self, response: str) -> str:
        """
        Extract LaTeX code from response, handling markdown code blocks.
        
        Ensures we only get content from \documentclass to \end{document},
        removing any markdown formatting or extra text.
        """
        logger.debug("Extracting LaTeX from response")
        logger.debug(f"Response length: {len(response)} characters")
        
        text = response
        
        # Step 1: If wrapped in markdown code blocks, extract the inner content first
        # Pattern to match ```latex ... ``` or ``` ... ```
        pattern = r"```(?:latex)?\s*(.*?)```"
        match = re.search(pattern, text, re.DOTALL)
        
        if match:
            logger.debug("Found markdown code block, extracting inner content")
            text = match.group(1).strip()
        
        # Step 2: Now extract exactly from \documentclass to \end{document}
        # This ensures we get only valid LaTeX content
        if "\\documentclass" not in text:
            logger.error("Response does not contain \\documentclass")
            raise ValueError("Response does not contain valid LaTeX code (missing \\documentclass)")
        
        if "\\end{document}" not in text:
            logger.error("Response does not contain \\end{document}")
            raise ValueError("Response does not contain valid LaTeX code (missing \\end{document})")
        
        # Find the start: \documentclass
        start_idx = text.find("\\documentclass")
        
        # Find the end: \end{document} (last occurrence to be safe)
        end_idx = text.rfind("\\end{document}")
        end_idx += len("\\end{document}")
        
        # Extract only the LaTeX content
        latex_code = text[start_idx:end_idx].strip()
        
        logger.debug(f"Extracted LaTeX from index {start_idx} to {end_idx}")
        logger.debug(f"LaTeX starts with: {latex_code[:50]}...")
        logger.debug(f"LaTeX ends with: ...{latex_code[-50:]}")
        
        # Validate the extraction
        if not latex_code.startswith("\\documentclass"):
            logger.error("Extracted LaTeX does not start with \\documentclass")
            raise ValueError("LaTeX extraction failed - invalid start")
        
        if not latex_code.endswith("\\end{document}"):
            logger.error("Extracted LaTeX does not end with \\end{document}")
            raise ValueError("LaTeX extraction failed - invalid end")
        
        logger.info(f"Successfully extracted LaTeX code ({len(latex_code)} characters)")
        return latex_code

    def _post_process_latex(self, latex_code: str) -> str:
        """
        Apply post-processing fixes to the LaTeX code.
        
        Fixes:
        1. Change font size from 11pt to 10pt for better fit on one page
        2. Fix common LaTeX syntax errors from LLM output
        3. Fix special characters that break compilation
        """
        logger.debug("Applying post-processing fixes to LaTeX")
        
        # Fix 1: Change 11pt to 10pt for better page fit
        latex_code = re.sub(
            r'\\documentclass\[letterpaper,\s*11pt\]',
            r'\\documentclass[letterpaper,10pt]',
            latex_code
        )
        logger.debug("Changed font size from 11pt to 10pt")
        
        # Fix 2: Fix common \labelitemii syntax error
        # Wrong: \renewcommand{\labelitemii}{{\circ$}}
        # Wrong: \renewcommand{\labelitemii}{{$\circ}}  
        # Correct: \renewcommand{\labelitemii}{$\circ$}
        latex_code = re.sub(
            r'\\renewcommand\{\\labelitemii\}\s*\{\s*\{?\s*\\circ\s*\$\s*\}?\s*\}',
            r'\\renewcommand{\\labelitemii}{$\\circ$}',
            latex_code
        )
        latex_code = re.sub(
            r'\\renewcommand\{\\labelitemii\}\s*\{\s*\{?\s*\$\s*\\circ\s*\}?\s*\}',
            r'\\renewcommand{\\labelitemii}{$\\circ$}',
            latex_code
        )
        # Also handle double braces variation
        latex_code = re.sub(
            r'\\renewcommand\{\\labelitemii\}\s*\{\s*\{\s*\$?\\circ\$?\s*\}\s*\}',
            r'\\renewcommand{\\labelitemii}{$\\circ$}',
            latex_code
        )
        logger.debug("Fixed labelitemii syntax if present")
        
        # Fix 3: Fix < and > characters in text mode
        # These need to be wrapped in math mode: $<$ and $>$
        # But we need to be careful not to break existing math mode or commands
        
        # First, protect existing valid uses (math mode, commands)
        # Replace < and > that are NOT already in math mode or part of commands
        
        # Pattern to find < or > that are likely in text (not in math mode or URLs)
        # This handles cases like "<1s" or ">50%" in regular text
        
        # Fix standalone < followed by numbers/text (like <1s, <100ms)
        latex_code = re.sub(
            r'(?<!\\)(?<!\$)<(\d)',
            r'$<$\1',
            latex_code
        )
        
        # Fix standalone > followed by numbers/text (like >50%, >100)
        latex_code = re.sub(
            r'(?<!\\)(?<!\$)>(\d)',
            r'$>$\1',
            latex_code
        )
        
        # Fix < or > between spaces or at word boundaries (but not in URLs or commands)
        # Be more conservative here to avoid breaking things
        latex_code = re.sub(
            r'\s<\s',
            r' $<$ ',
            latex_code
        )
        latex_code = re.sub(
            r'\s>\s',
            r' $>$ ',
            latex_code
        )
        
        logger.debug("Fixed < and > characters")
        
        # Fix 4: Fix potential issues with empty href
        latex_code = re.sub(
            r'\\href\{\}\{',
            r'\\textbf{',
            latex_code
        )
        logger.debug("Fixed empty href if present")
        
        # Fix 5: Fix potential double dollar signs
        latex_code = latex_code.replace('$$\\circ$$', '$\\circ$')
        latex_code = latex_code.replace('$$<$$', '$<$')
        latex_code = latex_code.replace('$$>$$', '$>$')
        
        # Fix 6: Fix unescaped # character (common in LLM output)
        # But be careful not to escape already escaped ones or command definitions
        # Only fix # that appears in text content (after { and before })
        latex_code = re.sub(
            r'(?<!\\)#(?!\d)',  # # not preceded by \ and not followed by digit (param)
            r'\\#',
            latex_code
        )
        
        # Fix 7: Fix unescaped & character (but not in tabular column specs)
        # This is tricky because & is used in tables. Only fix obvious text cases.
        # Pattern: & surrounded by word characters (like "R&D" should be "R\&D")
        latex_code = re.sub(
            r'(\w)&(\w)',
            r'\1\\&\2',
            latex_code
        )
        
        # Fix 8: Remove any trailing/leading whitespace issues
        lines = latex_code.split('\n')
        # Remove completely empty lines at start/end but preserve internal structure
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        latex_code = '\n'.join(lines)
        
        logger.info("Post-processing completed")
        return latex_code

import asyncio
from typing import Dict, List, Callable, Optional
from datetime import datetime
import logging
import shutil
import re

from models.task import Task, TaskStatus, TaskStep, StepProgress, TaskCreate
from services.gemini_client import GeminiClient
from services.latex_compiler import LaTeXCompiler, CompilationError, CompilationAttempt
from services.pdf_extractor import PDFTextExtractor
from services.text_to_pdf import TextToPDFConverter
from services.settings_manager import get_settings_manager
from services.prompt_manager import get_prompt_manager
from services.pdf_page_counter import validate_single_page
from services.latex_utils import process_latex_response
from config import settings

logger = logging.getLogger(__name__)


class TaskManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self.tasks: Dict[str, Task] = {}
        self.task_counter = 0
        self._progress_callbacks: List[Callable] = []

        # Initialize services
        logger.info("Initializing TaskManager services...")
        self.gemini_client = GeminiClient()
        self.settings_manager = get_settings_manager()
        self.prompt_manager = get_prompt_manager()
        self.latex_compiler = LaTeXCompiler(max_retries=settings.max_latex_retries)
        self.pdf_extractor = PDFTextExtractor()
        self.text_to_pdf = TextToPDFConverter()
        logger.info("TaskManager initialized successfully")

    def register_progress_callback(self, callback: Callable):
        """Register a callback to be called on progress updates."""
        self._progress_callbacks.append(callback)
        logger.debug(f"Registered progress callback. Total callbacks: {len(self._progress_callbacks)}")

    async def _notify_progress(
        self,
        task: Task,
        step: TaskStep,
        status: TaskStatus,
        message: str = "",
        attempt: int = 0,
    ):
        """Notify all registered callbacks of progress."""
        update = {
            "task_id": task.id,
            "task_number": task.task_number,
            "step": step.value,
            "status": status.value,
            "message": message,
            "attempt": attempt,
        }

        # Update task's step progress
        for step_progress in task.steps:
            if step_progress.step == step:
                step_progress.status = status
                step_progress.message = message
                step_progress.attempt = attempt
                if status == TaskStatus.RUNNING:
                    step_progress.started_at = datetime.now()
                elif status in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
                    step_progress.completed_at = datetime.now()

        # Log progress update
        log_level = logging.ERROR if status == TaskStatus.FAILED else logging.INFO
        logger.log(log_level, f"Task {task.task_number} [{task.id}] - {step.value}: {status.value} - {message}")

        for callback in self._progress_callbacks:
            try:
                await callback(update)
            except Exception as e:
                logger.error(f"Progress callback error: {e}", exc_info=True)

    def create_task(self, task_data: TaskCreate) -> Task:
        """Create a new task."""
        self.task_counter += 1
        
        # Get generate_cover_letter setting - use task_data if provided, else use settings
        generate_cover_letter = task_data.generate_cover_letter
        if generate_cover_letter is None:
            generate_cover_letter = self.settings_manager.get('generate_cover_letter', True)
        
        task = Task(
            task_number=self.task_counter, 
            job_description=task_data.job_description,
            generate_cover_letter=generate_cover_letter
        )
        self.tasks[task.id] = task
        logger.info(f"Created task {task.task_number} [{task.id}] (cover_letter={task.generate_cover_letter})")
        logger.debug(f"Task job description: {task.job_description[:100]}..." if task.job_description else "Empty job description")
        return task

    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> List[Task]:
        """Get all tasks."""
        return list(self.tasks.values())

    def update_task_job_description(self, task_id: str, job_description: str) -> Optional[Task]:
        """Update task's job description."""
        task = self.tasks.get(task_id)
        if task and task.status == TaskStatus.PENDING:
            task.job_description = job_description
            logger.info(f"Updated job description for task {task.task_number} [{task_id}]")
            return task
        logger.warning(f"Failed to update job description for task {task_id}")
        return None

    def update_task_settings(self, task_id: str, job_description: str = None, 
                             generate_cover_letter: bool = None) -> Optional[Task]:
        """Update task settings (job description and/or cover letter option)."""
        task = self.tasks.get(task_id)
        if task and task.status == TaskStatus.PENDING:
            if job_description is not None:
                task.job_description = job_description
                logger.info(f"Updated job description for task {task.task_number} [{task_id}]")
            
            if generate_cover_letter is not None:
                task.generate_cover_letter = generate_cover_letter
                # Update steps based on the new setting
                task.steps = [
                    StepProgress(step=TaskStep.GENERATE_RESUME),
                    StepProgress(step=TaskStep.COMPILE_LATEX),
                ]
                if generate_cover_letter:
                    task.steps.extend([
                        StepProgress(step=TaskStep.EXTRACT_TEXT),
                        StepProgress(step=TaskStep.GENERATE_COVER_LETTER),
                        StepProgress(step=TaskStep.CREATE_COVER_PDF),
                    ])
                logger.info(f"Updated generate_cover_letter to {generate_cover_letter} for task {task.task_number} [{task_id}]")
            
            return task
        logger.warning(f"Failed to update settings for task {task_id}")
        return None

    async def run_task(self, task_id: str):
        """Run a task asynchronously."""
        task = self.tasks.get(task_id)
        if not task:
            logger.error(f"Task {task_id} not found")
            raise ValueError(f"Task {task_id} not found")

        task.status = TaskStatus.RUNNING
        start_time = datetime.now()
        
        # Get settings
        enforce_resume_one_page = self.settings_manager.get('enforce_resume_one_page', True)
        enforce_cover_letter_one_page = self.settings_manager.get('enforce_cover_letter_one_page', True)
        max_page_retry_attempts = self.settings_manager.get('max_page_retry_attempts', 3)
        
        logger.info(f"{'='*60}")
        logger.info(f"Starting task {task.task_number} [{task_id}]")
        logger.info(f"Job description length: {len(task.job_description)} characters")
        logger.info(f"Generate cover letter: {task.generate_cover_letter}")
        logger.info(f"Enforce resume 1-page: {enforce_resume_one_page}")
        logger.info(f"Enforce cover letter 1-page: {enforce_cover_letter_one_page}")
        logger.info(f"{'='*60}")

        try:
            # Step 1: Generate Resume
            logger.info(f"Task {task.task_number}: Step 1 - Generating Resume")
            await self._notify_progress(
                task,
                TaskStep.GENERATE_RESUME,
                TaskStatus.RUNNING,
                "Generating resume with Gemini 3...",
            )
            
            # Get prompt with template substitutions
            resume_prompt = self.prompt_manager.get_resume_prompt_with_substitutions(
                task.job_description
            )
            
            raw_response = await self.gemini_client.generate_resume(
                resume_prompt,
                task_id=task.id,
                task_number=task.task_number
            )
            
            # Extract and process LaTeX from response
            latex_code = process_latex_response(raw_response)
            await self._notify_progress(
                task,
                TaskStep.GENERATE_RESUME,
                TaskStatus.COMPLETED,
                "Resume LaTeX generated",
            )
            logger.info(f"Task {task.task_number}: Resume generation completed")

            # Step 2: Compile LaTeX with retry logic (and page validation)
            logger.info(f"Task {task.task_number}: Step 2 - Compiling LaTeX")
            await self._notify_progress(
                task,
                TaskStep.COMPILE_LATEX,
                TaskStatus.RUNNING,
                "Compiling LaTeX to PDF...",
            )

            resume_pdf_path = await self._compile_latex_with_retry_and_page_check(
                task, latex_code, enforce_resume_one_page, max_page_retry_attempts
            )

            await self._notify_progress(
                task, TaskStep.COMPILE_LATEX, TaskStatus.COMPLETED, "Resume PDF created"
            )
            logger.info(f"Task {task.task_number}: LaTeX compilation completed")

            # Initialize variables for file naming
            company_name = "Resume"
            safe_company_name = "Resume"
            cover_letter_pdf_path = None

            # Cover letter generation (conditional)
            if task.generate_cover_letter:
                # Step 3: Extract Text
                logger.info(f"Task {task.task_number}: Step 3 - Extracting Text")
                await self._notify_progress(
                    task,
                    TaskStep.EXTRACT_TEXT,
                    TaskStatus.RUNNING,
                    "Extracting text from PDF...",
                )
                resume_text = self.pdf_extractor.extract(resume_pdf_path)
                await self._notify_progress(
                    task,
                    TaskStep.EXTRACT_TEXT,
                    TaskStatus.COMPLETED,
                    f"Extracted {len(resume_text)} characters",
                )
                logger.info(f"Task {task.task_number}: Text extraction completed ({len(resume_text)} chars)")

                # Step 4: Generate Cover Letter
                logger.info(f"Task {task.task_number}: Step 4 - Generating Cover Letter")
                await self._notify_progress(
                    task,
                    TaskStep.GENERATE_COVER_LETTER,
                    TaskStatus.RUNNING,
                    "Generating cover letter with Gemini 3...",
                )
                
                # Get prompt with template substitutions
                cover_letter_prompt = self.prompt_manager.get_cover_letter_prompt_with_substitutions(
                    resume_text, task.job_description
                )
                
                cover_letter_text = await self.gemini_client.generate_cover_letter(
                    cover_letter_prompt,
                    task_id=task.id,
                    task_number=task.task_number
                )
                
                # Extract company name from cover letter (6th line in standard format)
                company_name = self._extract_company_name(cover_letter_text)
                safe_company_name = self._sanitize_filename(company_name)
                logger.info(f"Task {task.task_number}: Extracted company name: '{company_name}'")
                
                await self._notify_progress(
                    task,
                    TaskStep.GENERATE_COVER_LETTER,
                    TaskStatus.COMPLETED,
                    "Cover letter generated",
                )
                logger.info(f"Task {task.task_number}: Cover letter generation completed")

                # Step 5: Create Cover Letter PDF (with page validation)
                logger.info(f"Task {task.task_number}: Step 5 - Creating Cover Letter PDF")
                await self._notify_progress(
                    task,
                    TaskStep.CREATE_COVER_PDF,
                    TaskStatus.RUNNING,
                    "Creating cover letter PDF...",
                )
                
                # Create cover letter PDF with page check
                cover_letter_pdf_path = await self._create_cover_letter_with_page_check(
                    task, cover_letter_text, resume_text, safe_company_name,
                    enforce_cover_letter_one_page, max_page_retry_attempts
                )
                
                await self._notify_progress(
                    task,
                    TaskStep.CREATE_COVER_PDF,
                    TaskStatus.COMPLETED,
                    "Cover letter PDF created",
                )
                logger.info(f"Task {task.task_number}: Cover letter PDF created at {cover_letter_pdf_path}")
            else:
                logger.info(f"Task {task.task_number}: Skipping cover letter generation (disabled)")

            # Move resume to final location with proper name (including company name if available)
            final_resume_path = self._get_unique_output_path(
                f"resume_{safe_company_name}", ".pdf"
            )
            shutil.copy(resume_pdf_path, final_resume_path)
            logger.info(f"Task {task.task_number}: Resume PDF saved to {final_resume_path}")

            # Update task with results
            task.resume_pdf_path = str(final_resume_path)
            if cover_letter_pdf_path:
                task.cover_letter_pdf_path = str(cover_letter_pdf_path)
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()

            elapsed_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"{'='*60}")
            logger.info(f"Task {task.task_number} [{task_id}] COMPLETED in {elapsed_time:.2f} seconds")
            logger.info(f"Resume: {final_resume_path}")
            logger.info(f"Cover Letter: {cover_letter_pdf_path}")
            logger.info(f"{'='*60}")

            # Send final completion update
            final_step = TaskStep.CREATE_COVER_PDF if task.generate_cover_letter else TaskStep.COMPILE_LATEX
            await self._notify_progress(
                task,
                final_step,
                TaskStatus.COMPLETED,
                "All files generated successfully",
            )

        except Exception as e:
            elapsed_time = (datetime.now() - start_time).total_seconds()
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            
            logger.error(f"{'='*60}")
            logger.error(f"Task {task.task_number} [{task_id}] FAILED after {elapsed_time:.2f} seconds")
            logger.error(f"Error: {e}", exc_info=True)
            logger.error(f"{'='*60}")

            # Mark current step as failed
            for step in task.steps:
                if step.status == TaskStatus.RUNNING:
                    step.status = TaskStatus.FAILED
                    step.message = str(e)
                    await self._notify_progress(
                        task, step.step, TaskStatus.FAILED, str(e)
                    )

            raise

    async def _compile_latex_with_retry_and_page_check(
        self, task: Task, initial_latex: str, 
        enforce_one_page: bool, max_page_retries: int
    ):
        """
        Compile LaTeX with retry logic and page count validation.
        """
        self.latex_compiler.clear_attempts()
        current_latex = initial_latex
        last_error = None
        max_attempts = max(settings.max_latex_retries, max_page_retries)

        for attempt in range(1, max_attempts + 1):
            logger.info(f"Task {task.task_number}: LaTeX compilation attempt {attempt}/{max_attempts}")
            
            await self._notify_progress(
                task,
                TaskStep.COMPILE_LATEX,
                TaskStatus.RUNNING,
                f"Compilation attempt {attempt}/{max_attempts}"
                + (" (with feedback)" if attempt > 1 else ""),
                attempt=attempt,
            )

            # Run compilation in thread pool to not block
            loop = asyncio.get_event_loop()
            result: CompilationAttempt = await loop.run_in_executor(
                None,
                self.latex_compiler.compile_once,
                current_latex,
                f"resume_task_{task.task_number}",
                attempt,
            )
            
            result.used_error_feedback = attempt > 1
            self.latex_compiler.add_attempt(result)

            if result.success:
                # Check page count if enforcement is enabled
                if enforce_one_page and result.pdf_path:
                    is_single_page, page_count = validate_single_page(result.pdf_path)
                    
                    if not is_single_page and page_count > 0:
                        logger.warning(f"Task {task.task_number}: Resume has {page_count} pages, expected 1")
                        
                        if attempt < max_attempts:
                            # Regenerate with page count feedback
                            await self._notify_progress(
                                task,
                                TaskStep.COMPILE_LATEX,
                                TaskStatus.RUNNING,
                                f"Resume is {page_count} pages. Regenerating to fit 1 page...",
                                attempt=attempt,
                            )
                            
                            page_feedback = f"""
The resume compiled successfully but is {page_count} pages long. 
It MUST be exactly 1 page. Please:
1. Remove less important bullet points
2. Condense descriptions
3. Use shorter phrases
4. Remove less relevant experiences/projects
5. Reduce spacing if possible

Generate a new version that fits exactly 1 page.
"""
                            try:
                                resume_prompt = self.prompt_manager.get_resume_prompt_with_substitutions(
                                    task.job_description
                                )
                                raw_response = await self.gemini_client.generate_resume_with_error_feedback(
                                    resume_prompt, page_feedback, current_latex,
                                    task_id=task.id, task_number=task.task_number, attempt=attempt + 1
                                )
                                current_latex = process_latex_response(raw_response)
                                continue
                            except Exception as e:
                                logger.error(f"Task {task.task_number}: Failed to regenerate for page count: {e}")
                        else:
                            logger.warning(f"Task {task.task_number}: Accepting {page_count}-page resume after max attempts")
                
                logger.info(f"Task {task.task_number}: LaTeX compilation succeeded on attempt {attempt}")
                return result.pdf_path

            last_error = result.error_log
            logger.warning(f"Task {task.task_number}: LaTeX compilation attempt {attempt} failed")
            logger.debug(f"Error log: {last_error[:500]}...")

            # For subsequent attempts, regenerate LaTeX with error feedback
            if attempt < max_attempts:
                logger.info(f"Task {task.task_number}: Regenerating LaTeX with error feedback")
                await self._notify_progress(
                    task,
                    TaskStep.COMPILE_LATEX,
                    TaskStatus.RUNNING,
                    f"Regenerating LaTeX with error feedback...",
                    attempt=attempt,
                )
                
                try:
                    resume_prompt = self.prompt_manager.get_resume_prompt_with_substitutions(
                        task.job_description
                    )
                    raw_response = await self.gemini_client.generate_resume_with_error_feedback(
                        resume_prompt, last_error, current_latex,
                        task_id=task.id, task_number=task.task_number, attempt=attempt + 1
                    )
                    current_latex = process_latex_response(raw_response)
                except Exception as e:
                    logger.error(f"Task {task.task_number}: Failed to regenerate LaTeX: {e}")

        # All attempts failed
        logger.error(f"Task {task.task_number}: LaTeX compilation failed after all attempts")
        task.failed_latex_attempts = [a.latex_code for a in self.latex_compiler.attempts]
        raise CompilationError(
            f"LaTeX compilation failed after {max_attempts} attempts",
            self.latex_compiler.attempts,
        )

    async def _create_cover_letter_with_page_check(
        self, task: Task, cover_letter_text: str, resume_text: str,
        safe_company_name: str, enforce_one_page: bool, max_retries: int
    ):
        """
        Create cover letter PDF with page count validation.
        """
        current_text = cover_letter_text
        
        for attempt in range(1, max_retries + 1):
            # Create filename with company name
            cover_letter_pdf_path = self._get_unique_output_path(
                f"cover_letter_{safe_company_name}", ".pdf"
            )
            self.text_to_pdf.convert(current_text, cover_letter_pdf_path)
            
            # Check page count if enforcement is enabled
            if enforce_one_page:
                is_single_page, page_count = validate_single_page(cover_letter_pdf_path)
                
                if not is_single_page and page_count > 0:
                    logger.warning(f"Task {task.task_number}: Cover letter has {page_count} pages, expected 1")
                    
                    if attempt < max_retries:
                        await self._notify_progress(
                            task,
                            TaskStep.CREATE_COVER_PDF,
                            TaskStatus.RUNNING,
                            f"Cover letter is {page_count} pages. Regenerating shorter...",
                        )
                        
                        # Regenerate with page count feedback
                        page_feedback_prompt = self.prompt_manager.get_cover_letter_prompt_with_substitutions(
                            resume_text, task.job_description
                        )
                        page_feedback_prompt += f"""

IMPORTANT: The previous cover letter was {page_count} pages. It MUST be exactly 1 page.
Please write a more concise version:
1. Keep only the most impactful points
2. Use shorter sentences
3. Remove redundant information
4. Keep the 3-paragraph structure but make each paragraph shorter
"""
                        try:
                            current_text = await self.gemini_client.generate_cover_letter(
                                page_feedback_prompt,
                                task_id=task.id,
                                task_number=task.task_number
                            )
                            continue
                        except Exception as e:
                            logger.error(f"Task {task.task_number}: Failed to regenerate cover letter: {e}")
                    else:
                        logger.warning(f"Task {task.task_number}: Accepting {page_count}-page cover letter after max attempts")
            
            return cover_letter_pdf_path
        
        return cover_letter_pdf_path

    def _get_unique_output_path(self, base_name: str, extension: str):
        """Get unique output path with conflict resolution."""
        from pathlib import Path
        from datetime import datetime

        settings.output_dir.mkdir(parents=True, exist_ok=True)

        target = settings.output_dir / f"{base_name}{extension}"
        if not target.exists():
            return target

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return settings.output_dir / f"{base_name}_{timestamp}{extension}"

    def _extract_company_name(self, cover_letter_text: str) -> str:
        """Extract company name from cover letter text."""
        lines = cover_letter_text.strip().split('\n')
        non_empty_lines = [line.strip() for line in lines if line.strip()]
        
        if len(non_empty_lines) >= 6:
            company_name = non_empty_lines[5].strip()
            if not company_name.lower().startswith('dear') and len(company_name) < 100:
                logger.debug(f"Extracted company name from line 6: '{company_name}'")
                return company_name
        
        # Fallback pattern matching
        found_date = False
        for i, line in enumerate(non_empty_lines):
            line = line.strip()
            if re.search(r'\d{4}|January|February|March|April|May|June|July|August|September|October|November|December', line, re.IGNORECASE):
                found_date = True
                continue
            if found_date:
                if any(title in line.lower() for title in ['hiring manager', 'recruiter', 'hr ', 'human resources', 'dear']):
                    continue
                if re.search(r'\b[A-Z]{2}\b|,\s*[A-Z]{2}\s*\d{5}', line):
                    continue
                if len(line) > 2 and len(line) < 100:
                    logger.debug(f"Extracted company name by pattern matching: '{line}'")
                    return line
        
        logger.warning("Could not extract company name from cover letter, using default")
        return "Unknown_Company"

    def _sanitize_filename(self, name: str) -> str:
        """Sanitize a string to be safe for use in filenames."""
        safe_name = re.sub(r'[\s\-]+', '_', name)
        safe_name = re.sub(r'[<>:"/\\|?*]', '', safe_name)
        safe_name = re.sub(r'[^\w\.]', '_', safe_name)
        safe_name = re.sub(r'_+', '_', safe_name)
        safe_name = safe_name.strip('_')
        if len(safe_name) > 50:
            safe_name = safe_name[:50].rstrip('_')
        if not safe_name:
            safe_name = "Unknown_Company"
        logger.debug(f"Sanitized filename: '{name}' -> '{safe_name}'")
        return safe_name


# Singleton instance
task_manager = TaskManager()

import asyncio
from typing import Dict, List, Callable, Optional
from datetime import datetime
import logging
import shutil

from models.task import Task, TaskStatus, TaskStep, StepProgress, TaskCreate
from services.gemini_client import GeminiClient
from services.resume_generator import ResumeGenerator
from services.cover_letter_generator import CoverLetterGenerator
from services.latex_compiler import LaTeXCompiler, CompilationError, CompilationAttempt
from services.pdf_extractor import PDFTextExtractor
from services.text_to_pdf import TextToPDFConverter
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
        self.gemini_client = GeminiClient()
        self.resume_generator = ResumeGenerator(
            settings.prompts_dir / "Resume_Prompts.txt", self.gemini_client
        )
        self.cover_letter_generator = CoverLetterGenerator(
            settings.prompts_dir / "Cover_Letter_Prompt.txt", self.gemini_client
        )
        self.latex_compiler = LaTeXCompiler(max_retries=settings.max_latex_retries)
        self.pdf_extractor = PDFTextExtractor()
        self.text_to_pdf = TextToPDFConverter()

    def register_progress_callback(self, callback: Callable):
        """Register a callback to be called on progress updates."""
        self._progress_callbacks.append(callback)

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

        for callback in self._progress_callbacks:
            try:
                await callback(update)
            except Exception as e:
                logger.error(f"Progress callback error: {e}")

    def create_task(self, task_data: TaskCreate) -> Task:
        """Create a new task."""
        self.task_counter += 1
        task = Task(
            task_number=self.task_counter, job_description=task_data.job_description
        )
        self.tasks[task.id] = task
        logger.info(f"Created task {task.id} (Task {task.task_number})")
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
            return task
        return None

    async def run_task(self, task_id: str):
        """Run a task asynchronously."""
        task = self.tasks.get(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")

        task.status = TaskStatus.RUNNING

        try:
            # Step 1: Generate Resume
            await self._notify_progress(
                task,
                TaskStep.GENERATE_RESUME,
                TaskStatus.RUNNING,
                "Generating resume with Gemini 3...",
            )
            latex_code = await self.resume_generator.generate(task.job_description)
            await self._notify_progress(
                task,
                TaskStep.GENERATE_RESUME,
                TaskStatus.COMPLETED,
                "Resume LaTeX generated",
            )

            # Step 2: Compile LaTeX with retry logic
            # Attempt 1: Same prompt
            # Attempts 2-3: With error feedback
            await self._notify_progress(
                task,
                TaskStep.COMPILE_LATEX,
                TaskStatus.RUNNING,
                "Compiling LaTeX to PDF...",
            )

            resume_pdf_path = await self._compile_latex_with_retry(
                task, latex_code
            )

            await self._notify_progress(
                task, TaskStep.COMPILE_LATEX, TaskStatus.COMPLETED, "Resume PDF created"
            )

            # Step 3: Extract Text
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

            # Step 4: Generate Cover Letter
            await self._notify_progress(
                task,
                TaskStep.GENERATE_COVER_LETTER,
                TaskStatus.RUNNING,
                "Generating cover letter with Gemini 3...",
            )
            cover_letter_text = await self.cover_letter_generator.generate(
                resume_text, task.job_description
            )
            await self._notify_progress(
                task,
                TaskStep.GENERATE_COVER_LETTER,
                TaskStatus.COMPLETED,
                "Cover letter generated",
            )

            # Step 5: Create Cover Letter PDF
            await self._notify_progress(
                task,
                TaskStep.CREATE_COVER_PDF,
                TaskStatus.RUNNING,
                "Creating cover letter PDF...",
            )
            cover_letter_pdf_path = self._get_unique_output_path(
                f"cover_letter_task_{task.task_number}", ".pdf"
            )
            self.text_to_pdf.convert(cover_letter_text, cover_letter_pdf_path)
            await self._notify_progress(
                task,
                TaskStep.CREATE_COVER_PDF,
                TaskStatus.COMPLETED,
                "Cover letter PDF created",
            )

            # Move resume to final location with proper name
            final_resume_path = self._get_unique_output_path(
                f"resume_task_{task.task_number}", ".pdf"
            )
            shutil.copy(resume_pdf_path, final_resume_path)

            # Update task with results
            task.resume_pdf_path = str(final_resume_path)
            task.cover_letter_pdf_path = str(cover_letter_pdf_path)
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()

            logger.info(f"Task {task.id} completed successfully")

            # Send final completion update
            await self._notify_progress(
                task,
                TaskStep.CREATE_COVER_PDF,
                TaskStatus.COMPLETED,
                "All files generated successfully",
            )

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            logger.error(f"Task {task.id} failed: {e}")

            # Mark current step as failed
            for step in task.steps:
                if step.status == TaskStatus.RUNNING:
                    step.status = TaskStatus.FAILED
                    step.message = str(e)
                    await self._notify_progress(
                        task, step.step, TaskStatus.FAILED, str(e)
                    )

            raise

    async def _compile_latex_with_retry(self, task: Task, initial_latex: str):
        """
        Compile LaTeX with retry logic:
        - Attempt 1: Try with the original LaTeX code
        - Attempts 2-3: If failed, regenerate with error feedback
        """
        self.latex_compiler.clear_attempts()
        current_latex = initial_latex
        last_error = None

        for attempt in range(1, settings.max_latex_retries + 1):
            await self._notify_progress(
                task,
                TaskStep.COMPILE_LATEX,
                TaskStatus.RUNNING,
                f"Compilation attempt {attempt}/{settings.max_latex_retries}"
                + (" (with error feedback)" if attempt > 1 else ""),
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
                return result.pdf_path

            last_error = result.error_log
            logger.warning(f"Compilation attempt {attempt} failed")

            # For attempts 2 and 3, regenerate LaTeX with error feedback
            if attempt < settings.max_latex_retries:
                await self._notify_progress(
                    task,
                    TaskStep.COMPILE_LATEX,
                    TaskStatus.RUNNING,
                    f"Regenerating LaTeX with error feedback...",
                    attempt=attempt,
                )
                
                try:
                    current_latex = await self.resume_generator.generate_with_error_feedback(
                        task.job_description, last_error, current_latex
                    )
                except Exception as e:
                    logger.error(f"Failed to regenerate LaTeX: {e}")
                    # Continue with the same LaTeX code if regeneration fails

        # All attempts failed
        task.failed_latex_attempts = [a.latex_code for a in self.latex_compiler.attempts]
        raise CompilationError(
            f"LaTeX compilation failed after {settings.max_latex_retries} attempts",
            self.latex_compiler.attempts,
        )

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


# Singleton instance
task_manager = TaskManager()

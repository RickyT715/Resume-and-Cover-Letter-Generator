from enum import Enum
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
import uuid


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class TaskStep(str, Enum):
    GENERATE_RESUME = "generate_resume"
    COMPILE_LATEX = "compile_latex"
    EXTRACT_TEXT = "extract_text"
    GENERATE_COVER_LETTER = "generate_cover_letter"
    CREATE_COVER_PDF = "create_cover_pdf"


class StepProgress(BaseModel):
    step: TaskStep
    status: TaskStatus = TaskStatus.PENDING
    message: str = ""
    attempt: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class Task(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    task_number: int
    job_description: str
    status: TaskStatus = TaskStatus.PENDING
    generate_cover_letter: bool = True  # Default: generate both resume and cover letter
    steps: List[StepProgress] = Field(default_factory=list)
    resume_pdf_path: Optional[str] = None
    cover_letter_pdf_path: Optional[str] = None
    error_message: Optional[str] = None
    failed_latex_attempts: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None

    def model_post_init(self, __context):
        if not self.steps:
            # Always include resume generation steps
            self.steps = [
                StepProgress(step=TaskStep.GENERATE_RESUME),
                StepProgress(step=TaskStep.COMPILE_LATEX),
            ]
            # Add cover letter steps only if enabled
            if self.generate_cover_letter:
                self.steps.extend([
                    StepProgress(step=TaskStep.EXTRACT_TEXT),
                    StepProgress(step=TaskStep.GENERATE_COVER_LETTER),
                    StepProgress(step=TaskStep.CREATE_COVER_PDF),
                ])


class TaskCreate(BaseModel):
    job_description: str = ""
    generate_cover_letter: bool = True  # Default: generate both


class TaskUpdate(BaseModel):
    job_description: Optional[str] = None
    generate_cover_letter: Optional[bool] = None


class TaskProgressUpdate(BaseModel):
    task_id: str
    step: TaskStep
    status: TaskStatus
    message: str = ""
    attempt: int = 0

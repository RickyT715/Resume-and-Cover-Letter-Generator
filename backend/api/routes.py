from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from typing import List, Dict, Any
from pathlib import Path
from pydantic import BaseModel
from typing import Optional

from models.task import Task, TaskCreate, TaskUpdate
from services.task_manager import task_manager
from services.settings_manager import get_settings_manager
from services.prompt_manager import get_prompt_manager

router = APIRouter(prefix="/api")


class JobDescriptionUpdate(BaseModel):
    job_description: str


class TaskSettingsUpdate(BaseModel):
    job_description: Optional[str] = None
    generate_cover_letter: Optional[bool] = None


class AppSettingsUpdate(BaseModel):
    """Model for updating application settings."""
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    gemini_temperature: Optional[float] = None
    gemini_top_k: Optional[int] = None
    gemini_top_p: Optional[float] = None
    gemini_max_output_tokens: Optional[int] = None
    gemini_thinking_level: Optional[str] = None
    gemini_enable_search: Optional[bool] = None
    enforce_resume_one_page: Optional[bool] = None
    enforce_cover_letter_one_page: Optional[bool] = None
    max_page_retry_attempts: Optional[int] = None
    generate_cover_letter: Optional[bool] = None
    max_latex_retries: Optional[int] = None


class PromptUpdate(BaseModel):
    """Model for updating a prompt."""
    content: str


# ============== Settings Endpoints ==============

@router.get("/settings")
async def get_settings() -> Dict[str, Any]:
    """Get all application settings."""
    settings_manager = get_settings_manager()
    return settings_manager.get_all()


@router.put("/settings")
async def update_settings(data: AppSettingsUpdate) -> Dict[str, Any]:
    """Update application settings."""
    settings_manager = get_settings_manager()
    
    # Filter out None values
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    
    if not updates:
        return settings_manager.get_all()
    
    settings_manager.update(updates)
    return settings_manager.get_all()


@router.post("/settings/reset")
async def reset_settings() -> Dict[str, Any]:
    """Reset all settings to defaults."""
    settings_manager = get_settings_manager()
    settings_manager.reset_to_defaults()
    return settings_manager.get_all()


# ============== Prompts Endpoints ==============

@router.get("/prompts")
async def get_prompts() -> Dict[str, str]:
    """Get all prompts."""
    prompt_manager = get_prompt_manager()
    return prompt_manager.get_all_prompts()


@router.get("/prompts/{prompt_key}")
async def get_prompt(prompt_key: str) -> Dict[str, str]:
    """Get a specific prompt."""
    prompt_manager = get_prompt_manager()
    
    valid_keys = ["resume_prompt", "cover_letter_prompt", "user_information", "resume_format"]
    if prompt_key not in valid_keys:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid prompt key. Valid keys are: {valid_keys}"
        )
    
    content = prompt_manager.get_prompt(prompt_key)
    return {"key": prompt_key, "content": content}


@router.put("/prompts/{prompt_key}")
async def update_prompt(prompt_key: str, data: PromptUpdate) -> Dict[str, str]:
    """Update a specific prompt."""
    prompt_manager = get_prompt_manager()
    
    valid_keys = ["resume_prompt", "cover_letter_prompt", "user_information", "resume_format"]
    if prompt_key not in valid_keys:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid prompt key. Valid keys are: {valid_keys}"
        )
    
    success = prompt_manager.update_prompt(prompt_key, data.content)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update prompt")
    
    return {"key": prompt_key, "content": data.content, "message": "Prompt updated successfully"}


@router.post("/prompts/reload")
async def reload_prompts() -> Dict[str, str]:
    """Reload all prompts from files."""
    prompt_manager = get_prompt_manager()
    prompt_manager.reload_prompts()
    return {"message": "Prompts reloaded successfully"}


# ============== Task Endpoints ==============


@router.post("/tasks", response_model=Task)
async def create_task(task_data: TaskCreate):
    """Create a new task."""
    task = task_manager.create_task(task_data)
    return task


@router.get("/tasks", response_model=List[Task])
async def get_tasks():
    """Get all tasks."""
    return task_manager.get_all_tasks()


@router.get("/tasks/{task_id}", response_model=Task)
async def get_task(task_id: str):
    """Get a specific task."""
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.put("/tasks/{task_id}/job-description")
async def update_job_description(task_id: str, data: JobDescriptionUpdate):
    """Update a task's job description."""
    task = task_manager.update_task_job_description(task_id, data.job_description)
    if not task:
        raise HTTPException(
            status_code=400, detail="Task not found or already started"
        )
    return task


@router.put("/tasks/{task_id}/settings")
async def update_task_settings(task_id: str, data: TaskSettingsUpdate):
    """Update task settings (job description and/or cover letter option)."""
    task = task_manager.update_task_settings(
        task_id, 
        job_description=data.job_description,
        generate_cover_letter=data.generate_cover_letter
    )
    if not task:
        raise HTTPException(
            status_code=400, detail="Task not found or already started"
        )
    return task


@router.post("/tasks/{task_id}/start")
async def start_task(task_id: str, background_tasks: BackgroundTasks):
    """Start processing a task."""
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != "pending":
        raise HTTPException(status_code=400, detail="Task already started or completed")

    if not task.job_description.strip():
        raise HTTPException(status_code=400, detail="Job description is required")

    # Run task in background
    background_tasks.add_task(task_manager.run_task, task_id)

    return {"message": "Task started", "task_id": task_id}


@router.get("/tasks/{task_id}/resume")
async def download_resume(task_id: str):
    """Download generated resume PDF."""
    task = task_manager.get_task(task_id)
    if not task or not task.resume_pdf_path:
        raise HTTPException(status_code=404, detail="Resume not found")

    file_path = Path(task.resume_pdf_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Resume file not found")

    return FileResponse(
        task.resume_pdf_path,
        media_type="application/pdf",
        filename=file_path.name,
    )


@router.get("/tasks/{task_id}/cover-letter")
async def download_cover_letter(task_id: str):
    """Download generated cover letter PDF."""
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if not task.generate_cover_letter:
        raise HTTPException(status_code=400, detail="Cover letter generation was not enabled for this task")
    
    if not task.cover_letter_pdf_path:
        raise HTTPException(status_code=404, detail="Cover letter not found")

    file_path = Path(task.cover_letter_pdf_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Cover letter file not found")

    return FileResponse(
        task.cover_letter_pdf_path,
        media_type="application/pdf",
        filename=file_path.name,
    )


@router.get("/tasks/{task_id}/failed-latex")
async def get_failed_latex(task_id: str):
    """Get failed LaTeX attempts for debugging."""
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {"failed_attempts": task.failed_latex_attempts}

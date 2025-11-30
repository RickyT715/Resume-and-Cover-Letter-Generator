from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from typing import List
from pathlib import Path
from pydantic import BaseModel

from models.task import Task, TaskCreate
from services.task_manager import task_manager

router = APIRouter(prefix="/api")


class JobDescriptionUpdate(BaseModel):
    job_description: str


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
        filename=f"resume_task_{task.task_number}.pdf",
    )


@router.get("/tasks/{task_id}/cover-letter")
async def download_cover_letter(task_id: str):
    """Download generated cover letter PDF."""
    task = task_manager.get_task(task_id)
    if not task or not task.cover_letter_pdf_path:
        raise HTTPException(status_code=404, detail="Cover letter not found")

    file_path = Path(task.cover_letter_pdf_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Cover letter file not found")

    return FileResponse(
        task.cover_letter_pdf_path,
        media_type="application/pdf",
        filename=f"cover_letter_task_{task.task_number}.pdf",
    )


@router.get("/tasks/{task_id}/failed-latex")
async def get_failed_latex(task_id: str):
    """Get failed LaTeX attempts for debugging."""
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {"failed_attempts": task.failed_latex_attempts}

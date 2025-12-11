from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import logging

# Import config first to initialize logging
from config import settings, setup_logging

from api.routes import router
from api.websocket import manager, progress_callback
from services.task_manager import task_manager

# Get logger after config initializes logging
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Resume & Cover Letter Generator",
    description="Automated resume and cover letter generation with Gemini 3",
    version="2.0.0",
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register progress callback
task_manager.register_progress_callback(progress_callback)

# Include REST routes
app.include_router(router)


@app.on_event("startup")
async def startup_event():
    """Log application startup."""
    logger.info("="*60)
    logger.info("Resume & Cover Letter Generator Starting")
    logger.info(f"Model: {settings.gemini_model}")
    logger.info(f"Output directory: {settings.output_dir}")
    logger.info(f"Logs directory: {settings.logs_dir}")
    logger.info(f"Responses directory: {settings.responses_dir}")
    logger.info("="*60)


@app.on_event("shutdown")
async def shutdown_event():
    """Log application shutdown."""
    logger.info("Resume & Cover Letter Generator Shutting Down")


# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    logger.info(f"WebSocket client connected from {websocket.client}")
    try:
        while True:
            # Keep connection alive, receive any client messages
            data = await websocket.receive_text()
            logger.debug(f"Received WebSocket message: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info(f"WebSocket client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        manager.disconnect(websocket)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "model": settings.gemini_model}


# Serve static files (for production)
# Uncomment the following lines when deploying with built frontend
# frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
# if frontend_dist.exists():
#     app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    
    logger.info("Starting server via uvicorn")
    uvicorn.run(app, host=settings.host, port=settings.port)

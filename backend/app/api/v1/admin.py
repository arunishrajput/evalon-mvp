"""Admin-only introspection endpoints."""

from fastapi import APIRouter

from app.core.model_queue import get_model_queue_manager

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/model/status")
async def model_status() -> dict:
    """Return the live `ModelQueueManager` health check: reachability, holder, queue depth."""
    manager = get_model_queue_manager()
    return await manager.health_check()

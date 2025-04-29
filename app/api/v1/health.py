from fastapi import APIRouter
from datetime import datetime, timezone

# Create a FastAPI router instance
router = APIRouter()


@router.get("/readiness")
async def readiness_check() -> dict:
    """
    Kubernetes readiness probe endpoint.
    Checks if the service is ready to accept traffic.
    """
    return {"status": "ready", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/liveness")
async def liveness_check() -> dict:
    """
    Kubernetes liveness probe endpoint.
    Verifies if the service is running and responsive.
    """
    return {"status": "alive", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/sentry-debug")
async def trigger_error():
    division_by_zero = 1 / 0
    return division_by_zero

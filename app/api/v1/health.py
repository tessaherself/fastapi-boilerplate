# app/v1/health.py
from fastapi import APIRouter
from typing import Dict
from datetime import datetime, timezone

# Create a FastAPI router instance
router = APIRouter()


@router.get("/readiness")
async def readiness_check() -> Dict:
    """
    Kubernetes readiness probe endpoint.
    Checks if the service is ready to accept traffic.
    """
    return {"status": "ready", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/liveness")
async def liveness_check() -> Dict:
    """
    Kubernetes liveness probe endpoint.
    Verifies if the service is running and responsive.
    """
    return {"status": "alive", "timestamp": datetime.now(timezone.utc).isoformat()}

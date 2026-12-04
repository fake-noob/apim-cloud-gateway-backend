import os
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import FastAPI, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

# Crucial for Azure APIM Consumption tier: force OpenAPI 3.0.1 instead of 3.1.0
app = FastAPI(
    title="Cloud Gateway Protected Task API",
    version="1.0.0",
    description="Backend service protected by Azure API Management (Zero-Trust Gateway Verification).",
    openapi_version="3.0.1",
)

# Secret shared ONLY between Azure APIM and this backend (set via Render Environment Variable)
GATEWAY_SECRET = os.getenv("GATEWAY_SECRET", "")


def verify_gateway(x_gateway_secret: Optional[str]):
    """Blocks any direct request that bypasses Azure API Management."""
    if not GATEWAY_SECRET:
        return  # Allows local testing when GATEWAY_SECRET is unset
    if x_gateway_secret != GATEWAY_SECRET:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Direct backend access forbidden. Requests must route through Azure API Management.",
        )


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=100, example="Configure APIM Rate Limit")
    priority: str = Field(default="medium", pattern="^(low|medium|high)$", example="high")


class TaskItem(TaskCreate):
    id: int
    created_at: str


tasks_db: List[TaskItem] = [
    TaskItem(
        id=1,
        title="Provision Azure APIM Consumption Instance",
        priority="high",
        created_at="2026-12-05T00:00:00Z",
    )
]


@app.get("/health", tags=["System"])
def health_check():
    """Public health probe for Render & APIM availability checks."""
    return {
        "status": "healthy",
        "service": "cloud-gateway-backend",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/tasks", response_model=List[TaskItem], tags=["Tasks"])
def list_tasks(x_gateway_secret: Optional[str] = Header(default=None)):
    verify_gateway(x_gateway_secret)
    return tasks_db


@app.post("/tasks", response_model=TaskItem, status_code=status.HTTP_201_CREATED, tags=["Tasks"])
def create_task(payload: TaskCreate, x_gateway_secret: Optional[str] = Header(default=None)):
    verify_gateway(x_gateway_secret)
    new_task = TaskItem(
        id=len(tasks_db) + 1,
        title=payload.title,
        priority=payload.priority,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    tasks_db.append(new_task)
    return new_task


@app.get("/admin/audit", tags=["Admin"])
def admin_audit(request: Request, x_gateway_secret: Optional[str] = Header(default=None)):
    verify_gateway(x_gateway_secret)
    return {
        "total_tasks": len(tasks_db),
        "gateway_verified": True,
        "forwarded_for": request.headers.get("x-forwarded-for", "direct"),
    }
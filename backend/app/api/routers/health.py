"""Healthcheck básico de la API, DB y Redis."""
from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.redis_client import redis_client

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(db: DbSession) -> dict[str, str]:
    db_ok = redis_ok = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001
        db_ok = f"error: {e}"
    try:
        await redis_client.ping()
    except Exception as e:  # noqa: BLE001
        redis_ok = f"error: {e}"
    return {"status": "ok", "database": db_ok, "redis": redis_ok}

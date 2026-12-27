from fastapi import APIRouter, Header, HTTPException

from app.config import get_settings
from app.services.memory import purge_expired

router = APIRouter(tags=["internal"])


@router.post("/internal/purge-memory")
def purge_memory(x_cron_secret: str | None = Header(default=None, alias="X-Cron-Secret")):
    settings = get_settings()
    if not settings.cron_secret or x_cron_secret != settings.cron_secret:
        raise HTTPException(status_code=401, detail={"error": {"code": "unauthorized", "message": "Invalid cron secret"}})
    deleted = purge_expired()
    return {"status": "ok", "deleted": deleted}

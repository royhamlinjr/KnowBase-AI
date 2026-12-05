from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.documents import router as documents_router
from app.core.config import settings
from app.core.database import check_database_connection

app = FastAPI(title=settings.app_name, version="0.1.0")

allowed_origins = [settings.frontend_url]
if settings.environment == "development":
    for dev_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
        if dev_origin not in allowed_origins:
            allowed_origins.append(dev_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(conversations_router)
app.include_router(dashboard_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return API and database health status."""
    db_status = check_database_connection()
    return {
        "status": "ok",
        "service": settings.app_name,
        "database": db_status,
    }

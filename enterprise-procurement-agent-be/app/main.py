import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import settings
from .database import SessionLocal, get_db
from .migrate import run_migrations
from .routers import auth, dashboard, requests
from .schemas import HealthOut
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("procurement")


def init_database() -> None:
    if settings.auto_migrate:
        run_migrations()
    if settings.seed_demo_data:
        with SessionLocal() as session:
            if seed(session):
                logger.info("Demo accounts created (password: demo-password).")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    for warning in settings.warnings:
        logger.warning(warning)
    init_database()
    yield


app = FastAPI(
    title="Enterprise Procurement Agent API",
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_api_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.enable_api_docs else None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count"],
)
app.include_router(auth.router, prefix="/api")
app.include_router(requests.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/health", response_model=HealthOut, tags=["health"])
@app.get("/api/health", response_model=HealthOut, tags=["health"], include_in_schema=False)
def health(response: Response, db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Database health check failed")
        response.status_code = 503
        return HealthOut(status="degraded", database="unavailable")
    return HealthOut(status="ok", database="ok")

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("viralcut")


def cleanup_expired() -> int:
    """Delete uploads/exports older than TEMP_FILE_TTL_HOURS."""
    s = get_settings()
    cutoff, n = time.time() - s.temp_file_ttl_hours * 3600, 0
    for sub in ("uploads", "exports"):
        d = s.data_dir / sub
        if d.exists():
            for f in d.iterdir():
                if f.is_file() and f.stat().st_mtime < cutoff:
                    f.unlink(missing_ok=True)
                    n += 1
    return n


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings().validate_for_production()
    log.info("expired files removed: %d", cleanup_expired())
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="ViralCut AI", version="0.1.0", lifespan=lifespan,
                  docs_url=None if s.is_production else "/docs")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.error("unhandled error on %s: %s", request.url.path, type(exc).__name__)  # never log bodies/headers
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    app.include_router(router)
    return app


app = create_app()

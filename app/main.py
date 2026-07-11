import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.db import SessionLocal
from app.routes import router
from app.services.reminder_service import process_due_reminders, reminder_delivery_configured
from app.web import BASE_DIR, templates


settings = get_settings()
logger = logging.getLogger(__name__)


async def _reminder_scheduler() -> None:
    while True:
        session = SessionLocal()
        try:
            await asyncio.to_thread(process_due_reminders, session)
        except Exception:
            logger.exception("Reminder scheduler iteration failed")
        finally:
            session.close()
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler_task: asyncio.Task | None = None
    if reminder_delivery_configured():
        scheduler_task = asyncio.create_task(_reminder_scheduler())
    try:
        yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            try:
                await scheduler_task
            except asyncio.CancelledError:
                pass


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.middleware("http")
async def require_login(request: Request, call_next):
    path = request.url.path
    is_public = (
        path == "/login"
        or path == "/health"
        or path == "/offline"
        or path == "/manifest.webmanifest"
        or path == "/service-worker.js"
        or path.startswith("/static/")
    )
    if not is_public and not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=303)
    return await call_next(request)


app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    same_site="lax",
    https_only=settings.session_secure,
)

app.include_router(router)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.get("/health", response_class=HTMLResponse)
def health() -> str:
    return "ok"


@app.get("/offline", response_class=HTMLResponse)
def offline_page(request: Request):
    return templates.TemplateResponse(request, "pages/offline.html", {"request": request})


@app.get("/manifest.webmanifest")
def manifest() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/service-worker.js")
def service_worker() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "service-worker.js", media_type="text/javascript")

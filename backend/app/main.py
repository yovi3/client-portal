from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import asyncio
import logging
import os

from .config import get_settings
from .api import auth, cases, clients, users, documents, sms, ws, invites, leads, conversations, file_requests, preferences, bridge, document_readings
from .api.utils import is_allowed_origin, normalize_origin
from .database import SessionLocal
from .services import document_reading, document_templates, texting

logging.basicConfig(level=logging.INFO)
settings = get_settings()

# WARNING: uploads/ is on local disk and is wiped on App Service restart/redeploy.
# This is acceptable only for MVP. Replace with Azure Blob Storage before clients
# upload anything they cannot easily re-upload.
# Uploaded files live in UPLOAD_DIRECTORY (settings), e.g. C:\APPS\DssConnect\data\uploads on robo.
UPLOAD_DIRECTORY = settings.upload_directory
os.makedirs(UPLOAD_DIRECTORY, exist_ok=True)


async def _document_read(conversation_id: int) -> None:
    """Open screens reload the conversation's documents."""
    await ws.manager.broadcast(texting.activity_event(conversation_id), ws.STAFF_ACTIVITY_ROOM)


@asynccontextmanager
async def lifespan(_: FastAPI):
    with SessionLocal() as db:
        document_templates.ensure_defaults(db)  # a new portal starts with the usual documents
    reading = asyncio.create_task(document_reading.worker(_document_read)) if settings.document_reading_worker else None
    yield
    if reading:
        reading.cancel()


app = FastAPI(lifespan=lifespan)

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Backend is running"}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def csrf_origin_guard(request: Request, call_next):
    """Block cross-site state-changing requests that rely on auth cookies (CSRF defense).

    Public endpoints without auth cookies (Twilio webhooks, bridge X-Bridge-Key calls,
    public client upload links) are unaffected.
    """
    if request.method in MUTATING_METHODS and (
        settings.auth_cookie_name in request.cookies
        or settings.refresh_cookie_name in request.cookies
    ):
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
        host = request.headers.get("host")
        forwarded_host = request.headers.get("x-forwarded-host")
        scheme = (request.headers.get("x-forwarded-proto") or request.url.scheme or "http").split(",")[0].strip()

        if origin is not None:
            if not is_allowed_origin(origin, host=host, forwarded_host=forwarded_host, scheme=scheme):
                return JSONResponse(status_code=403, content={"detail": "Cross-site request blocked."})
        elif referer is not None:
            if not is_allowed_origin(referer, host=host, forwarded_host=forwarded_host, scheme=scheme):
                return JSONResponse(status_code=403, content={"detail": "Cross-site request blocked."})
        elif sec_fetch_site == "cross-site":
            return JSONResponse(status_code=403, content={"detail": "Cross-site request blocked."})

        if sec_fetch_site == "cross-site":
            # A cross-site request is only permitted from an explicitly allowlisted origin
            # (e.g., split-domain Azure Static Web App + App Service).
            explicit = {
                norm for norm in (normalize_origin(o) for o in [*settings.cors_allow_origins, settings.client_base_url]) if norm
            }
            if normalize_origin(origin) not in explicit:
                return JSONResponse(status_code=403, content={"detail": "Cross-site request blocked."})

    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(clients.router)
app.include_router(users.router)
app.include_router(documents.router)
app.include_router(sms.router)
app.include_router(ws.router)
app.include_router(invites.router)
app.include_router(leads.router)
app.include_router(conversations.router)
app.include_router(file_requests.router)
app.include_router(document_readings.router)
app.include_router(preferences.router)
app.include_router(bridge.router)
app.include_router(bridge.staff_router)

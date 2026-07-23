from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.v1.auth import router as auth_router
from app.api.v1.files import router as files_router
from app.services.s3_service import ensure_bucket_exists


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_bucket_exists()
    yield


app = FastAPI(title="File Storage", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

app.include_router(auth_router, prefix="/api/v1")
app.include_router(files_router, prefix="/api/v1")


@app.get("/")
async def root(request: Request):
    return RedirectResponse(url="/dashboard")


@app.get("/register")
async def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html")


@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html")


@app.get("/dashboard")
async def dashboard_page(request: Request):
    access_token = request.cookies.get("access_token")
    if not access_token:
        return RedirectResponse(url="/login")

    return templates.TemplateResponse(request, "dashboard.html")


@app.get("/health")
async def health():
    return {"status": "ok"}

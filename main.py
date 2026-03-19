"""
B2B SaaS EdTech Platform — Live Classroom API
=============================================
FastAPI application entry point.

Run with:
    uvicorn main:app --reload --port 8000

Interactive docs: http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
# Import models so SQLAlchemy registers them before creating tables
import models  # noqa: F401

from routers import tenants, auth_router, classrooms

# ─── Create all DB tables ──────────────────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ─── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="EdTech Platform — Live Classroom API",
    description=(
        "B2B SaaS EdTech platform with multi-tenant isolation.\n\n"
        "**Phase 1**: Live Classrooms\n\n"
        "Auth flow: Register → Login → use Bearer token in all protected endpoints."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── CORS (open for Postman / local dev) ──────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ───────────────────────────────────────────────────────────────────
app.include_router(tenants.router)
app.include_router(auth_router.router)
app.include_router(classrooms.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "EdTech Platform — Live Classroom API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}

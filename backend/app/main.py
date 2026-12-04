from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database import engine, initialize_database
from app.routers import academic, auth, courses, grades, materials, study_logs, tasks


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database(engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="EASY FINAL 用户、课程与复习任务 API。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(courses.router, prefix=settings.api_prefix)
app.include_router(tasks.router, prefix=settings.api_prefix)
app.include_router(materials.router, prefix=settings.api_prefix)
app.include_router(study_logs.router, prefix=settings.api_prefix)
app.include_router(grades.router, prefix=settings.api_prefix)
app.include_router(academic.router, prefix=settings.api_prefix)

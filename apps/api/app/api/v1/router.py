from fastapi import APIRouter

from app.api.v1 import admin, documents, health, jobs, ops, sessions, status

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(status.router)
api_router.include_router(sessions.router)
api_router.include_router(documents.router)
api_router.include_router(admin.router)
api_router.include_router(jobs.router)
api_router.include_router(ops.router)

from fastapi import APIRouter

from app.api.routes import audits, autofix, findings, projects, website

router = APIRouter(prefix="/api/v1")
router.include_router(projects.router)
router.include_router(audits.router)
router.include_router(findings.router)
router.include_router(autofix.router)
router.include_router(website.router)

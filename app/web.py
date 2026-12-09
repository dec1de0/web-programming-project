"""Serve the browser application from the same origin as the API."""

from pathlib import Path
from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(include_in_schema=False)
ROOT = Path(__file__).resolve().parent / "web"


@router.get("/")
@router.get("/login")
@router.get("/register")
@router.get("/audit/new")
@router.get("/analyzing")
@router.get("/projects")
@router.get("/projects/{project_id}")
@router.get("/reports/{audit_id}")
@router.get("/reviews/{review_id}")
@router.get("/website-reviews/{review_id}")
def frontend():
    return FileResponse(ROOT / "index.html", headers={"Cache-Control": "no-store"})

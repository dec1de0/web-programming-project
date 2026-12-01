from fastapi import APIRouter, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from fastapi.responses import JSONResponse

router = APIRouter(tags=["Health"])


@router.get("/ready")
def ready(request: Request):
    try:
        with request.app.state.session_factory() as session:
            revision = session.scalar(text("SELECT version_num FROM alembic_version"))
        if revision != "0003":
            return JSONResponse(
                status_code=503,
                content={
                    "status": "unavailable",
                    "detail": "Database migrations are required",
                },
            )
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return {"status": "ok", "database": "connected", "schema": revision}

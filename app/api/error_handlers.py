from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse

from app.errors import (
    DomainError,
    ResourceConflict,
    ResourceNotFound,
    ServiceUnavailable,
    UpstreamError,
    RateLimited,
)
from app.schemas.common import ErrorDetail, ErrorResponse


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        if request.url.path in {
            "/auth/register",
            "/auth/login",
        } or request.url.path.endswith(
            (
                "/ai-audits",
                "/github/connect",
                "/repository-review",
                "/generate-fixes",
                "/publish",
                "/website-review",
            )
        ):
            errors = [
                {
                    # An unknown field name is supplied by the caller and could contain a secret.
                    "loc": e["loc"][:-1]
                    if e["type"] == "extra_forbidden"
                    else e["loc"],
                    "msg": e["msg"],
                    "type": e["type"],
                }
                for e in exc.errors()
            ]
            return JSONResponse(status_code=422, content={"detail": errors})
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        status = 422
        if isinstance(exc, ResourceNotFound):
            status = 404
        elif isinstance(exc, ResourceConflict):
            status = 409
        elif isinstance(exc, ServiceUnavailable):
            status = 503
        elif isinstance(exc, UpstreamError):
            status = 502
        elif isinstance(exc, RateLimited):
            status = 429
        body = ErrorResponse(error=ErrorDetail(code=exc.code, message=exc.message))
        return JSONResponse(status_code=status, content=body.model_dump())

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from app.web import router as web_router
from app.api.routes.readiness import router as readiness_router
from fastapi import FastAPI
from app.api.error_handlers import register_error_handlers
from app.api.router import router
from app.api.routes.health import router as health_router
from app.api.routes.auth import router as auth_router
from app.security import jwt_secret
from app.database import database_url, make_engine, session_factory


def create_app(url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application):
        configured_url = url or database_url()
        application.state.jwt_secret = jwt_secret()
        engine = make_engine(configured_url)
        application.state.session_factory = session_factory(engine)
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="BitRate API",
        version="0.4.0",
        lifespan=lifespan,
        description="Independent code/security and frontend design assessments.",
    )
    register_error_handlers(application)
    application.include_router(readiness_router)
    application.include_router(auth_router)
    application.include_router(health_router)
    application.include_router(router)
    application.mount(
        "/assets",
        StaticFiles(directory=Path(__file__).parent / "web" / "assets"),
        name="assets",
    )
    application.include_router(web_router)

    @application.middleware("http")
    async def request_limits(request, call_next):
        manual_ai = request.url.path.endswith("/ai-audits")
        review_request = request.url.path.endswith(
            (
                "/github/connect",
                "/repository-review",
                "/generate-fixes",
                "/publish",
                "/website-review",
            )
        )
        if (manual_ai or review_request) and request.method == "POST":
            limit = 3 * 1024 * 1024 if manual_ai else 64 * 1024
            chunks, size = [], 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "detail": "Submission too large. Use an image up to 2 MiB."
                            if manual_ai
                            else "Review request exceeds 64 KiB."
                        },
                    )
                chunks.append(chunk)
            request._body = b"".join(chunks)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.url.path.startswith(("/api/", "/auth/")):
            response.headers["Cache-Control"] = "no-store"
        if response.headers.get("content-type", "").startswith(
            "text/html"
        ) and request.url.path not in {"/docs", "/redoc", "/docs/oauth2-redirect"}:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; connect-src 'self'; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; "
                "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
            )
        return response

    return application


app = create_app()

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import admin, audit, auth, challenge, chat, flags, memory, sessions, team
from app.config import get_settings
from app.llm.redaction import install_redaction

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Cache-Control": "no-store",
}


def _error(status_code: int, message: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "data": None, "error": message},
        headers=headers,
    )


def create_app() -> FastAPI:
    install_redaction()
    settings = get_settings()
    app = FastAPI(title="HEPATOSCAN", docs_url=None if settings.env == "prod" else "/docs")

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return _error(exc.status_code, str(exc.detail), getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Report field locations only; never echo submitted values back.
        fields = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
        return _error(422, f"Invalid request: {fields}")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for router in (auth.router, sessions.router, challenge.router, flags.router, team.router, chat.router, memory.router, audit.router, admin.router):
        app.include_router(router)
    return app



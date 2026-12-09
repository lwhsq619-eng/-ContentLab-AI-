import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes.auth import router as auth_router
from app.api.routes.business import router as business_router
from app.core.config import settings
from app.core.errors import AppError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("图语 API 启动")
    try:
        from app.core.database import SessionLocal
        from app.services.job_service import recover_ai_app_jobs

        pending = recover_ai_app_jobs(SessionLocal)
        if pending:
            from app.api.routes.business import dispatch_ai_app_job

            dispatch_ai_app_job(pending[0])
            logger.info("恢复 AI 应用队列，共 %s 条", len(pending))
    except Exception:  # noqa: BLE001
        logger.warning("AI 应用队列恢复失败", exc_info=True)
    yield
    logger.info("图语 API 已停止")


app = FastAPI(title="图语 API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(auth_router)
app.include_router(business_router)


def error_response(status_code: int, code: str, message: str, details: Any = None) -> JSONResponse:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return JSONResponse(status_code=status_code, content={"error": error})


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    if exc.status_code >= 500:
        logger.error("Application error code=%s", exc.code)
    return error_response(exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
        for error in exc.errors()
    ]
    return error_response(422, "validation_error", "Request validation failed.", details)


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    messages = {404: "Resource not found.", 405: "Method not allowed."}
    return error_response(
        exc.status_code,
        "http_error",
        messages.get(exc.status_code, "Request could not be completed."),
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled request error", exc_info=exc)
    return error_response(500, "internal_error", "An unexpected error occurred.")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


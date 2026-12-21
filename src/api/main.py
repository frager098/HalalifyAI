from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from src.api.phase9_route import router, prediction_validation_error
from src.api.phase9_operation import PredictionOperationMiddleware
from src.api.halal_terminal_screening import router as halal_terminal_router

app = FastAPI(
    title="Halalify AI Service",
    description=(
        "AI service for Shariah screening, stock classification, "
        "portfolio optimization and backtesting."
    ),
    version="0.1.0",
)

app.include_router(router)
app.include_router(halal_terminal_router)
app.add_middleware(PredictionOperationMiddleware)
app.add_exception_handler(RequestValidationError, prediction_validation_error)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "Halalify AI Service",
        "documentation": "/docs",
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {
        "status": "healthy", 
        "service": "halalify-ai",
        "version": "0.1.0",
    }

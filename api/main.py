"""The CustomerIQ API.

Run from the project folder:  uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from api.database import engine
from api.prediction import ModelNotReady
from api.routes import router

logger = logging.getLogger("customeriq")

@asynccontextmanager
async def check_settings(app: FastAPI):
    """Stop at startup with a clear message if .env is missing."""
    engine()
    yield


app = FastAPI(
    title="CustomerIQ API",
    description="Customer churn predictions, analytics and retention planning.",
    version="1.0",
    lifespan=check_settings,
)
app.include_router(router)


@app.exception_handler(SQLAlchemyError)
def database_error(request: Request, error: SQLAlchemyError):
    # Log the details, but do not send them to the user. They can reveal the database setup.
    logger.error("Database error on %s: %s", request.url.path, error)
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is not available. Check that MySQL is running."},
    )


@app.exception_handler(ModelNotReady)
def model_error(request: Request, error: ModelNotReady):
    return JSONResponse(status_code=503, content={"detail": str(error)})

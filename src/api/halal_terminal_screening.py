"""Serve dated Halal Terminal FTSE verdicts for application display."""

from datetime import date, datetime, timezone
import logging
import os
from secrets import compare_digest
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..screening import halal_terminal


router = APIRouter(prefix="/fyp/screening", tags=["Shariah screening"])
logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False, scheme_name="InternalServiceBearer")
NO_STORE = {"Cache-Control": "no-store"}


def require_service_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
):
    token = os.getenv("AI_INTERNAL_SERVICE_TOKEN", "")
    if len(token) < 32 or any(char.isspace() for char in token):
        raise HTTPException(503, "Service authentication is unavailable", headers=NO_STORE)
    if credentials is None or not compare_digest(credentials.credentials.encode(), token.encode()):
        raise HTTPException(
            401, "Invalid service credentials", headers={**NO_STORE, "WWW-Authenticate": "Bearer"},
        )


@router.get("/halal-terminal", dependencies=[Depends(require_service_token)])
def halal_terminal_screening(response: Response, as_of: date | None = None):
    """Return one dated FTSE provider release for the Screening page."""
    try:
        tickers = halal_terminal.project_tickers()
        snapshot = halal_terminal.screening_snapshot(
            tickers, as_of=as_of or datetime.now(timezone.utc).date(),
        )
    except (OSError, ValueError, KeyError, sqlite3.Error) as error:
        logger.exception("Could not read the Halal Terminal screening snapshot")
        raise HTTPException(
            503, "Halal Terminal screening data is unavailable", headers=NO_STORE,
        ) from error
    response.headers.update(NO_STORE)
    return snapshot

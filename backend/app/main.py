"""Maboulangerie backend entry point.

FastAPI BFF (Backend For Frontend): the browser never talks to Keycloak directly, only to this
backend via a session cookie - see app/routers/auth.py and the root README.
"""

from importlib.metadata import PackageNotFoundError, version

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import KeycloakSettings
from app.routers.auth import router as auth_router

app = FastAPI(title="Maboulangerie API")

_keycloak_settings = KeycloakSettings()

# Explicit origin (not "*") required: credentialed cookie requests are rejected by browsers if
# allow_origins is a wildcard.
app.add_middleware(
    CORSMiddleware,
    allow_origins=_keycloak_settings.frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth")


def _app_version() -> str:
    """The version hatchling read from pyproject.toml's `[project] version` at build/install
    time - not duplicated anywhere, and bumped automatically by release-please."""
    try:
        return version("app-backend")
    except PackageNotFoundError:
        return "0.0.0-dev"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": _app_version()}

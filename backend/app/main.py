"""Maboulangerie backend entry point.

FastAPI BFF (Backend For Frontend): the browser never talks to Keycloak directly, only to this
backend via a session cookie - see app/routers/auth.py and the root README.
"""

import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis_fastapi import FastAPIRedis
from starlette.routing import Route

from app.config import KeycloakSettings, McpSettings
from app.mcp import internal as mcp_internal
from app.mcp.server import WithoutSlash, create_mcp_app
from app.routers.admin_services import keys_router as worker_keys_router
from app.routers.admin_services import router as admin_services_router
from app.routers.api_keys import router as api_keys_router
from app.routers.auth import router as auth_router
from app.routers.groups import router as groups_router
from app.routers.health import router as health_router
from app.routers.registry import router as registry_router
from app.routers.registry_tasks import router as registry_tasks_router
from app.routers.services import router as services_router
from app.routers.tasks import router as tasks_router

# MCP (Streamable HTTP) under /mcp, opened by an API key only (app/mcp/auth.py).
mcp_app = create_mcp_app() if McpSettings().MCP_ENABLED else None


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # The mounted MCP application has its own lifespan (its session manager), which Starlette does
    # not run for a mount.
    async with mcp_app.router.lifespan_context(mcp_app) if mcp_app else contextlib.nullcontext():
        yield


app = FastAPI(title="Maboulangerie API", lifespan=lifespan)

# Async Redis pool (REDIS_URL) for the group rate limits - see app/core/rate_limit.py.
FastAPIRedis(app).lifespan()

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
app.include_router(groups_router, prefix="/api")
app.include_router(api_keys_router, prefix="/api")
app.include_router(admin_services_router, prefix="/api")
app.include_router(worker_keys_router, prefix="/api")
app.include_router(health_router)
app.include_router(registry_router, prefix="/api")
app.include_router(services_router, prefix="/api")
app.include_router(tasks_router, prefix="/api")
app.include_router(registry_tasks_router, prefix="/api")
if mcp_app is not None:
    # The tools call the API above, in the process, with the key of the request.
    mcp_internal.bind(app)
    app.mount("/mcp", mcp_app)
    # Clients write the URL with or without the final slash: answer both, no redirect.
    app.router.routes.append(Route("/mcp", WithoutSlash(mcp_app)))

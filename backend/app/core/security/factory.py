import os
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import KeycloakSettings
from app.core.client_keys import context_from_client_key
from app.core.registry import CLIENT_KEY_PREFIX
from app.core.security.claims import decode_access_token, enrich_claims, extract_identity
from app.core.security.keycloak_client import keycloak_openid, session_store
from app.db import get_db


@dataclass
class RequestContext:
    user_id: str
    email: str
    roles: list[str]
    is_admin: bool
    first_name: str = ""
    last_name: str = ""
    email_verified: bool = False
    # Realm-wide Keycloak roles and Keycloak groups, for the profile page (never used to
    # authorize anything: `roles` and `is_admin` above are).
    realm_roles: list[str] = field(default_factory=list)
    keycloak_groups: list[str] = field(default_factory=list)
    # Set when the caller is a group's service account (an API key of that group).
    group_id: str | None = None
    # True when authenticated with an API key: such a caller can't manage keys.
    via_api_key: bool = False


class KeycloakToken:
    """Real verifier: a bearer access token (non-browser clients) or the BFF session cookie set
    by /api/auth/callback (browser clients)."""

    def __init__(self) -> None:
        self._keycloak_settings = KeycloakSettings()

    def __call__(self, request: Request) -> RequestContext:
        identity = self._from_bearer_token(request) or self._from_session_cookie(request)
        if identity is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
            )
        return RequestContext(**identity)

    def _from_bearer_token(self, request: Request) -> dict | None:
        authorization = request.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            return None
        token = authorization.removeprefix("Bearer ")
        try:
            # userinfo, not introspect: introspection requires the caller to be in the token's
            # own audience, which a resource server usually isn't.
            claims = keycloak_openid.userinfo(token)
            # userinfo does not include resource_access (client roles) nor realm_access, so we
            # decode the JWT payload to enrich the identity with role information.
            claims = enrich_claims(claims, decode_access_token(token))
        except Exception:
            return None
        return extract_identity(claims, self._keycloak_settings.KEYCLOAK_CLIENT_ID)

    def _from_session_cookie(self, request: Request) -> dict | None:
        session_id = request.cookies.get(self._keycloak_settings.SESSION_COOKIE_NAME)
        if not session_id:
            return None
        session = session_store.get_session(session_id)
        if session is None:
            return None
        return session.identity


class AllowAllAccess:
    """Dev/test verifier: no Keycloak, no Redis - a fixed identity for every request. Selected
    via VERIFY_TOKEN_MODEL=full-access (unit tests)."""

    def __call__(self, request: Request) -> RequestContext:
        return RequestContext(
            user_id="dev-user", email="dev@example.com", roles=["admin"], is_admin=True
        )


SECURITY_FACTORY = {"full-access": AllowAllAccess, "keycloak": KeycloakToken}


def get_token_verifier():
    strategy = SECURITY_FACTORY[os.environ.get("VERIFY_TOKEN_MODEL", "keycloak")]
    return strategy()


TokenVerifier = get_token_verifier()

# Declared purely so Swagger UI shows an "Authorize" button and lets a bearer token be tested
# from /docs - the actual token extraction/verification still happens inside
# KeycloakToken._from_bearer_token above, unaffected by this dependency. auto_error=False: a
# request with no/invalid Authorization header must still be able to fall through to the BFF
# session cookie below, never get rejected here before that check runs.
bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Keycloak access token. Browser clients authenticate via the BFF session "
    "cookie instead - this is only for testing endpoints directly from Swagger UI.",
)
_bearer_security = Security(bearer_scheme)


async def get_current_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    _credentials: HTTPAuthorizationCredentials | None = _bearer_security,
) -> RequestContext:
    api_key = request.headers.get("X-API-Key", "")
    if api_key.startswith(CLIENT_KEY_PREFIX):
        return await context_from_client_key(db, api_key)
    # The verification calls Keycloak in a blocking way: kept out of the event loop.
    return await run_in_threadpool(TokenVerifier, request)

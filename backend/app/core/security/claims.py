import base64
import json


def decode_access_token(token: str) -> dict:
    """Decode a JWT access token **without verifying its signature**.

    Signature verification is already handled by Keycloak's userinfo endpoint (which rejects
    invalid tokens). Here we only need the ``resource_access`` claim that Keycloak's userinfo
    does **not** return, so we decode the JWT payload to enrich the identity built from userinfo.
    """
    parts = token.split(".")
    if len(parts) < 2:
        return {}
    payload = parts[1]
    payload += "=" * (-len(payload) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return {}


def enrich_claims(userinfo: dict, access_token_claims: dict) -> dict:
    """Merge what Keycloak's userinfo does not return from the access token: the client roles
    (``resource_access``), the realm roles (``realm_access``) and, when the client has a group
    mapper, the groups. Userinfo wins for ``groups`` when it carries them."""
    return {
        **userinfo,
        "resource_access": access_token_claims.get("resource_access", {}),
        "realm_access": access_token_claims.get("realm_access", {}),
        "groups": userinfo.get("groups") or access_token_claims.get("groups", []),
    }


# Roles Keycloak gives every user of a realm: noise on a profile page, not a permission anyone
# granted.
_DEFAULT_REALM_ROLES = {"offline_access", "uma_authorization"}


def _realm_roles(claims: dict) -> list[str]:
    roles = claims.get("realm_access", {}).get("roles", [])
    return [
        role
        for role in roles
        if role not in _DEFAULT_REALM_ROLES and not role.startswith("default-roles-")
    ]


def extract_identity(claims: dict, client_id: str) -> dict | None:
    """Map Keycloak userinfo/token claims to the internal identity shape.

    Roles live under resource_access.<client_id>.roles for a client-scoped check, rather than
    the realm-wide roles every user gets by default.
    """
    user_id = claims.get("sub")
    if not user_id:
        return None

    roles = claims.get("resource_access", {}).get(client_id, {}).get("roles", [])
    return {
        "user_id": user_id,
        "email": claims.get("email", ""),
        "first_name": claims.get("given_name", ""),
        "last_name": claims.get("family_name", ""),
        "roles": roles,
        "is_admin": "admin" in roles or "realm-admin" in roles,
        "email_verified": claims.get("email_verified") is True,
        # Realm-wide roles and the Keycloak groups (e.g. "/mirai/team"): shown on the profile page.
        "realm_roles": _realm_roles(claims),
        "keycloak_groups": [str(group) for group in claims.get("groups", [])],
    }

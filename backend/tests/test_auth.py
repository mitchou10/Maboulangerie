from fastapi.testclient import TestClient

from app.core.security.claims import decode_access_token, enrich_claims, extract_identity
from app.main import app

client = TestClient(app)


def test_me_requires_authentication() -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_login_redirects_to_keycloak() -> None:
    response = client.get("/api/auth/login", follow_redirects=False)
    assert response.status_code == 307
    location = response.headers["location"]
    assert "/protocol/openid-connect/auth" in location
    assert "code_challenge=" in location


def test_extract_identity_maps_client_roles() -> None:
    claims = {
        "sub": "user-123",
        "email": "baker@example.com",
        "given_name": "Jean",
        "family_name": "Boulanger",
        "email_verified": True,
        "resource_access": {"maboulangerie-backend": {"roles": ["admin"]}},
        "realm_access": {
            "roles": ["offline_access", "uma_authorization", "default-roles-mirai", "mirai-staff"]
        },
        "groups": ["/mirai/team"],
    }
    identity = extract_identity(claims, "maboulangerie-backend")
    assert identity == {
        "user_id": "user-123",
        "email": "baker@example.com",
        "first_name": "Jean",
        "last_name": "Boulanger",
        "roles": ["admin"],
        "is_admin": True,
        "email_verified": True,
        "realm_roles": ["mirai-staff"],
        "keycloak_groups": ["/mirai/team"],
    }


def test_enrich_claims_takes_roles_and_groups_from_the_access_token() -> None:
    userinfo = {"sub": "u"}
    token = {
        "resource_access": {"c": {"roles": ["admin"]}},
        "realm_access": {"roles": ["staff"]},
        "groups": ["/g"],
    }
    assert enrich_claims(userinfo, token) == {
        "sub": "u",
        "resource_access": {"c": {"roles": ["admin"]}},
        "realm_access": {"roles": ["staff"]},
        "groups": ["/g"],
    }
    # Userinfo wins when it already carries the groups.
    assert enrich_claims({"sub": "u", "groups": ["/from-userinfo"]}, token)["groups"] == [
        "/from-userinfo"
    ]


def test_extract_identity_defaults_when_keycloak_sends_no_realm_roles_or_groups() -> None:
    identity = extract_identity({"sub": "u"}, "maboulangerie-backend")
    assert identity["realm_roles"] == []
    assert identity["keycloak_groups"] == []


def test_extract_identity_without_subject_returns_none() -> None:
    assert extract_identity({}, "maboulangerie-backend") is None


def test_decode_access_token_ignores_malformed_token() -> None:
    assert decode_access_token("not-a-jwt") == {}

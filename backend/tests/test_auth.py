from fastapi.testclient import TestClient

from app.core.security.claims import decode_access_token, extract_identity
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
    }


def test_extract_identity_without_subject_returns_none() -> None:
    assert extract_identity({}, "maboulangerie-backend") is None


def test_decode_access_token_ignores_malformed_token() -> None:
    assert decode_access_token("not-a-jwt") == {}

import uuid

from app.core.security.factory import RequestContext, get_current_user
from app.main import app


def sign_in_as(email: str, *, is_admin: bool) -> None:
    app.dependency_overrides[get_current_user] = lambda: RequestContext(
        user_id=str(uuid.uuid4()),
        email=email,
        roles=["admin"] if is_admin else [],
        is_admin=is_admin,
    )

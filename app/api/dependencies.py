from typing import Annotated
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.models import User
from app.security import token_user_id, unauthorized
from fastapi import Request
from sqlalchemy.exc import IntegrityError
from app.errors import ResourceConflict


def get_session(request: Request):
    """One transaction per request; commit before response, rollback on error, always close."""
    try:
        with request.app.state.session_factory() as session:
            with session.begin():
                yield session
    except IntegrityError as exc:
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", "")
        if constraint == "uq_users_username":
            raise ResourceConflict(
                "Username already registered", code="username_taken"
            ) from exc
        if constraint == "projects_name_key_key":
            raise ResourceConflict(
                "Project name already exists", code="project_name_taken"
            ) from exc
        raise ResourceConflict(
            "Operation conflicts with database constraints or related records",
            code="integrity_conflict",
        ) from exc


DBSession = Annotated[Session, Depends(get_session, scope="function")]
bearer = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    session: DBSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    if credentials is None:
        raise unauthorized()
    user_id = token_user_id(credentials.credentials, request.app.state.jwt_secret)
    user = session.get(User, user_id)
    if user is None:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user, scope="function")]

from fastapi import APIRouter, Request, Response
from app.api.dependencies import DBSession, CurrentUser
from app.schemas.auth import Credentials, UserRead, TokenRead
from app.schemas.common import ErrorResponse
from app.security import create_token, TOKEN_SECONDS
from app.services import auth

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=201,
    responses={409: {"model": ErrorResponse}},
)
def register(data: Credentials, session: DBSession):
    return auth.register(session, data)


@router.post(
    "/login",
    response_model=TokenRead,
    responses={401: {"description": "Invalid credentials"}},
)
def login(data: Credentials, session: DBSession, request: Request, response: Response):
    user = auth.authenticate(session, data)
    response.headers["Cache-Control"] = "no-store"
    return TokenRead(
        access_token=create_token(user.id, request.app.state.jwt_secret),
        expires_in=TOKEN_SECONDS,
    )


@router.get("/me", response_model=UserRead)
def current_profile(user: CurrentUser):
    return user

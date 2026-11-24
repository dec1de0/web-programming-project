from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import User
from app.schemas.auth import Credentials
from app.security import DUMMY_HASH, password_hasher, unauthorized


def register(session: Session, data: Credentials):
    user = User(
        username=data.username,
        password_hash=password_hasher.hash(data.password.get_secret_value()),
    )
    session.add(user)
    session.flush()
    return user


def authenticate(session: Session, data: Credentials):
    user = session.scalar(select(User).where(User.username == data.username))
    # Do a hash verification even when the username does not exist.
    valid = password_hasher.verify(
        data.password.get_secret_value(), user.password_hash if user else DUMMY_HASH
    )
    if user is None or not valid:
        raise unauthorized()
    return user

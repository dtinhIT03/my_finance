import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


DEFAULT_USERS = {
    "ericnguyen": "ericnguyen",
    "doanquy": "doanquy",
}


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def seed_default_users(session: Session) -> None:
    changed = False
    for username, password in DEFAULT_USERS.items():
        user = session.scalar(select(User).where(User.username == username))
        password_hash = hash_password(password)
        if user is None:
            session.add(User(username=username, password_hash=password_hash))
            changed = True
        elif user.password_hash != password_hash:
            user.password_hash = password_hash
            changed = True
    if changed:
        session.commit()


def authenticate_user(session: Session, username: str, password: str) -> User | None:
    seed_default_users(session)
    user = session.scalar(select(User).where(User.username == username.strip()))
    if user is None:
        return None
    return user if user.password_hash == hash_password(password) else None

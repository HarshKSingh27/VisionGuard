import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ValidationError
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import Token, UserCreate, UserLogin

logger = logging.getLogger(__name__)


def register_user(db: Session, user_data: UserCreate) -> Token:
    """Register a new user account and return a JWT bearer token."""
    normalized_email = user_data.email.strip().lower()
    existing_user = db.query(User).filter(User.email == normalized_email).first()
    if existing_user is not None:
        raise ValidationError(
            "An account with this email address already exists",
            status_code=409,
        )

    user = User(
        name=user_data.name.strip(),
        email=normalized_email,
        password_hash=hash_password(user_data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValidationError(
            "An account with this email address already exists",
            status_code=409,
        ) from exc

    db.refresh(user)
    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email}
    )
    return Token(access_token=access_token, token_type="bearer")


def authenticate_user(db: Session, login_data: UserLogin) -> Token:
    """Authenticate an existing user by email and password and issue a JWT."""
    normalized_email = login_data.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None:
        logger.warning("Login failed: user lookup returned no record")
        raise AuthenticationError("Invalid email or password")

    if not verify_password(login_data.password, user.password_hash):
        logger.warning(
            "Login failed: password verification failed for user_id=%s",
            user.id,
        )
        raise AuthenticationError("Invalid email or password")

    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email}
    )
    return Token(access_token=access_token, token_type="bearer")

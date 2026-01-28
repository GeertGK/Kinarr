"""Authentication service for password hashing and JWT handling."""

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.user import User
from app.schemas.auth import TokenData

# JWT settings
ALGORITHM = "HS256"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against a hash."""
    password_bytes = plain_password.encode('utf-8')
    hash_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(password_bytes, hash_bytes)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token.

    Args:
        data: Data to encode in the token
        expires_delta: Optional expiration time delta

    Returns:
        Encoded JWT token
    """
    settings = get_settings()
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.access_token_expire_minutes
        )

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> TokenData | None:
    """Decode and validate a JWT token.

    Args:
        token: The JWT token to decode

    Returns:
        TokenData if valid, None otherwise
    """
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        user_id: int = payload.get("user_id")
        if username is None:
            return None
        return TokenData(username=username, user_id=user_id)
    except JWTError:
        return None


async def authenticate_user(
    db: AsyncSession, username: str, password: str
) -> User | None:
    """Authenticate a user by username and password.

    Args:
        db: Database session
        username: Username to authenticate
        password: Password to verify

    Returns:
        User if authentication successful, None otherwise
    """
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None

    return user


async def get_user_by_username(db: AsyncSession, username: str) -> User | None:
    """Get a user by username.

    Args:
        db: Database session
        username: Username to look up

    Returns:
        User if found, None otherwise
    """
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    """Get a user by ID.

    Args:
        db: Database session
        user_id: User ID to look up

    Returns:
        User if found, None otherwise
    """
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_count(db: AsyncSession) -> int:
    """Get the total number of users.

    Args:
        db: Database session

    Returns:
        Number of users in the database
    """
    result = await db.execute(select(func.count(User.id)))
    return result.scalar() or 0


async def create_user(
    db: AsyncSession,
    username: str,
    password: str,
    display_name: str | None = None,
    is_admin: bool = False,
) -> User:
    """Create a new user.

    Args:
        db: Database session
        username: Username for the new user
        password: Plain text password (will be hashed)
        display_name: Optional display name
        is_admin: Whether the user is an admin

    Returns:
        The created User
    """
    hashed_password = get_password_hash(password)
    user = User(
        username=username,
        hashed_password=hashed_password,
        display_name=display_name,
        is_admin=is_admin,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def update_last_login(db: AsyncSession, user: User) -> None:
    """Update the last login timestamp for a user.

    Args:
        db: Database session
        user: User to update
    """
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()


async def get_first_admin(db: AsyncSession) -> User | None:
    """Get the first admin user.

    Args:
        db: Database session

    Returns:
        First admin User if exists, None otherwise
    """
    result = await db.execute(
        select(User).where(User.is_admin == True).order_by(User.id).limit(1)
    )
    return result.scalar_one_or_none()


async def update_user_credentials(
    db: AsyncSession,
    user: User,
    username: str | None = None,
    password: str | None = None,
) -> User:
    """Update user credentials.

    Args:
        db: Database session
        user: User to update
        username: New username (optional)
        password: New password (optional, will be hashed)

    Returns:
        Updated User
    """
    if username is not None:
        user.username = username
    if password is not None:
        user.hashed_password = get_password_hash(password)
    await db.flush()
    await db.refresh(user)
    return user

"""Authentication API endpoints."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.auth import (
    AdminUserInfo,
    LoginRequest,
    SetupRequest,
    SetupStatus,
    SetupWizardRequest,
    Token,
    UpdateCredentialsRequest,
    UserResponse,
)
from app.services.auth import (
    authenticate_user,
    create_access_token,
    create_user,
    get_first_admin,
    get_user_by_username,
    get_user_count,
    update_last_login,
    update_user_credentials,
)
from app.services.settings import get_setting, set_setting

router = APIRouter()


@router.get("/status", response_model=SetupStatus)
async def get_auth_status(db: AsyncSession = Depends(get_db)):
    """Get authentication status.

    Returns whether the app needs initial setup and if auth is enabled.
    """
    user_count = await get_user_count(db)
    auth_enabled = await get_setting("auth_enabled", False)
    setup_completed = await get_setting("setup_completed", False)

    # Needs setup if setup wizard hasn't been completed yet
    needs_setup = not setup_completed

    return SetupStatus(
        needs_setup=needs_setup,
        auth_enabled=auth_enabled,
        setup_completed=setup_completed,
    )


@router.post("/setup-wizard")
async def complete_setup_wizard(
    data: SetupWizardRequest,
    db: AsyncSession = Depends(get_db),
):
    """Complete the initial setup wizard.

    This endpoint handles both auth-enabled and no-auth setup modes.
    """
    # Check if setup already completed
    setup_completed = await get_setting("setup_completed", False)
    if setup_completed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Setup already completed",
        )

    # Save auth_enabled setting
    await set_setting("auth_enabled", data.auth_enabled, "bool")

    # If auth is enabled, create admin user
    token = None
    if data.auth_enabled:
        if not data.username or not data.password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username and password required when authentication is enabled",
            )

        # Check if user already exists
        existing = await get_user_by_username(db, data.username)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )

        # Create admin user
        user = await create_user(
            db,
            username=data.username,
            password=data.password,
            is_admin=True,
        )
        await update_last_login(db, user)
        await db.commit()

        # Create access token
        settings = get_settings()
        token = create_access_token(
            data={"sub": user.username, "user_id": user.id},
            expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        )

    # Mark setup as completed
    await set_setting("setup_completed", True, "bool")

    return {
        "message": "Setup completed successfully",
        "auth_enabled": data.auth_enabled,
        "token": token,
    }


@router.post("/setup", response_model=Token)
async def setup_first_user(
    data: SetupRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create the first admin user during initial setup.

    This endpoint only works when no users exist in the database.
    After the first user is created, this endpoint will return 403.
    """
    # Check if any users exist
    user_count = await get_user_count(db)
    if user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Setup already completed. Use login endpoint.",
        )

    # Check if username is already taken (edge case)
    existing = await get_user_by_username(db, data.username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        )

    # Create the first admin user
    user = await create_user(
        db,
        username=data.username,
        password=data.password,
        display_name=data.display_name,
        is_admin=True,
    )

    # Update last login
    await update_last_login(db, user)
    await db.commit()

    # Create access token
    settings = get_settings()
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )

    return Token(access_token=access_token)


@router.post("/login", response_model=Token)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate user and return JWT token."""
    user = await authenticate_user(db, data.username, data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Update last login
    await update_last_login(db, user)
    await db.commit()

    # Create access token
    settings = get_settings()
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )

    return Token(access_token=access_token)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
):
    """Get information about the currently authenticated user."""
    return current_user


@router.get("/admin", response_model=AdminUserInfo)
async def get_admin_info(db: AsyncSession = Depends(get_db)):
    """Get admin user info for settings page."""
    admin = await get_first_admin(db)
    if admin:
        return AdminUserInfo(username=admin.username, has_user=True)
    return AdminUserInfo(username="", has_user=False)


@router.put("/admin")
async def update_admin_credentials(
    data: UpdateCredentialsRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update admin user credentials.

    Creates admin user if none exists, otherwise updates existing.
    """
    admin = await get_first_admin(db)

    if admin is None:
        # No admin exists, create one
        if not data.username or not data.password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username and password required to create admin user",
            )
        admin = await create_user(
            db,
            username=data.username,
            password=data.password,
            is_admin=True,
        )
        await db.commit()
        return {"message": "Admin user created", "username": admin.username}

    # Update existing admin
    if data.username:
        # Check if username is taken by another user
        existing = await get_user_by_username(db, data.username)
        if existing and existing.id != admin.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )

    await update_user_credentials(
        db,
        admin,
        username=data.username,
        password=data.password,
    )
    await db.commit()

    return {"message": "Admin credentials updated", "username": admin.username}

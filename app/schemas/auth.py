"""Authentication schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class Token(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Data extracted from JWT token."""
    username: str | None = None
    user_id: int | None = None


class UserCreate(BaseModel):
    """Schema for creating a new user."""
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=6)
    display_name: str | None = None


class UserResponse(BaseModel):
    """Schema for user response (excludes password)."""
    id: int
    username: str
    display_name: str | None
    is_admin: bool
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    """Schema for login request."""
    username: str
    password: str


class SetupRequest(BaseModel):
    """Schema for first-time setup request."""
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=6)
    display_name: str | None = None


class SetupStatus(BaseModel):
    """Schema for setup status response."""
    needs_setup: bool
    auth_enabled: bool
    setup_completed: bool


class SetupWizardRequest(BaseModel):
    """Schema for setup wizard request."""
    auth_enabled: bool
    username: str | None = Field(None, min_length=3, max_length=100)
    password: str | None = Field(None, min_length=6)


class UpdateCredentialsRequest(BaseModel):
    """Schema for updating admin credentials."""
    username: str | None = Field(None, min_length=3, max_length=100)
    password: str | None = Field(None, min_length=6)


class AdminUserInfo(BaseModel):
    """Schema for admin user info (for settings page)."""
    username: str
    has_user: bool

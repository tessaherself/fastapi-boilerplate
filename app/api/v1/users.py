# app/api/v1/me.py
from fastapi import APIRouter, Depends, Security
from pydantic import BaseModel
from typing import Optional
from app.core.auth import UserInfo, get_current_user


router = APIRouter()


class MeResponse(BaseModel):
    """User profile response model"""
    id: str
    email: str
    name: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    preferred_username: Optional[str] = None
    roles: list[str] = []
    is_admin: bool = False

    # Additional fields that might be in the JWT token
    picture: Optional[str] = None
    locale: Optional[str] = None


@router.get("/me", response_model=MeResponse)
async def get_me(user: UserInfo = Depends(get_current_user)):
    """
    Get current authenticated user information.
    This endpoint can be used to test if authentication is working correctly.

    - Requires authentication via OAuth
    - Returns user information from the JWT token
    """
    return MeResponse(
        id=user.sub,
        email=user.email,
        name=user.name,
        given_name=user.given_name,
        family_name=user.family_name,
        preferred_username=user.preferred_username or user.email,
        roles=user.roles,
        is_admin=user.is_admin,
        # Add any additional fields that might be available in your JWT token
    )

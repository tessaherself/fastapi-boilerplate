# app/api/v1/me.py
from fastapi import APIRouter, Depends
from app.core.auth import UserInfo, get_current_user


router = APIRouter()


@router.get("/me", response_model=UserInfo)
async def get_me(user: UserInfo = Depends(get_current_user)):
    """
    Get current authenticated user information.
    This endpoint can be used to test if authentication is working correctly.

    - Requires authentication via OAuth
    - Returns user information from the JWT token
    """
    return user

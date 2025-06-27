import httpx
from typing import Optional
from fastapi import HTTPException, Depends
from pydantic import BaseModel, Field
from fastapi.security import OAuth2AuthorizationCodeBearer
from app.core.settings import settings
from app.utils.logging_utils import CustomLogger
from datetime import datetime


logger = CustomLogger(__name__)

# OAuth2 scheme for Swagger UI integration - using PKCE
oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/authorize",
    tokenUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/token",
    refreshUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/token",
    scopes={
        "openid": "OpenID Connect"
    }
)


class UserInfo(BaseModel):
    """User information model from Zitadel claims"""
    sub: str = Field(..., description="Subject identifier - user id")
    email: str = Field(..., description="User email")
    email_verified: bool = Field(..., description="Email verification status")
    family_name: Optional[str] = Field(None, description="User's family name")
    given_name: Optional[str] = Field(None, description="User's given name")
    locale: Optional[str] = Field(None, description="User's locale")
    name: Optional[str] = Field(None, description="User's full name")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    roles: dict = Field({}, description="User roles on project", alias="urn:zitadel:iam:org:project:roles")

    @property
    def is_admin(self) -> bool:
        """Check if user has admin role"""
        return "admin" in self.roles or settings.ADMIN_ROLE in self.roles


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInfo:
    """
    Get the current user info based on the provided token.
    """

    # User Info endpoint
    userinfo_url = f"{settings.ZITADEL_DOMAIN}/oidc/v1/userinfo"
    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(userinfo_url, headers=headers)
            if not response.is_success:
                try:
                    raise HTTPException(
                        status_code=response.status_code, detail=response.json())
                except Exception:
                    raise HTTPException(
                        status_code=response.status_code, detail=response.text)

        except httpx.HTTPStatusError as e:
            raise HTTPException(
                status_code=e.response.status_code, detail="Unauthorized")
        return UserInfo(**response.json())

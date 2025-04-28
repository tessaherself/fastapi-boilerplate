from pydantic import BaseModel, Field
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2AuthorizationCodeBearer
from typing import Optional, Dict, Any, List
import jwt
from datetime import datetime
from app.core.settings import settings
from app.utils.logging_utils import CustomLogger

logger = CustomLogger(__name__)

# OAuth2 scheme for Swagger UI integration - using PKCE
oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/authorize",
    tokenUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/token",
    scopes={
        "openid": "OpenID Connect",
        "profile": "User profile information",
        "email": "User email address",
        "offline_access": "Offline access (refresh token)"
    }
)


class UserInfo(BaseModel):
    """User information model from Zitadel claims"""
    sub: str = Field(..., description="Subject identifier")
    email: str = Field(..., description="User email")
    name: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    preferred_username: Optional[str] = None
    roles: List[str] = Field(default_factory=list, description="User roles")

    # Additional claims
    exp: Optional[int] = None
    iss: Optional[str] = None

    @property
    def is_admin(self) -> bool:
        """Check if user has admin role"""
        return "admin" in self.roles or settings.ADMIN_ROLE in self.roles


def validate_token(token: str) -> Dict[str, Any]:
    """Validate JWT token from Zitadel"""
    try:
        # For production, implement proper JWT validation with JWKS
        # This simplified version works for development
        options = {
            "verify_signature": settings.VERIFY_JWT_SIGNATURE,
            "verify_aud": settings.VERIFY_JWT_AUDIENCE,
            "verify_exp": True
        }

        # In production, fetch public key from Zitadel's JWKS endpoint
        payload = jwt.decode(
            token,
            options=options,
            audience=settings.ZITADEL_CLIENT_ID if settings.VERIFY_JWT_AUDIENCE else None,
            algorithms=["RS256"]
        )

        logger.debug(f"Token validated successfully: {payload.get('sub')}")
        return payload

    except jwt.ExpiredSignatureError:
        logger.warning("Token has expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        logger.error(f"Unexpected error validating token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication error",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInfo:
    """Get current user from token"""
    payload = validate_token(token)

    # Extract user information from token claims
    try:
        user_info = UserInfo(
            sub=payload.get("sub"),
            email=payload.get("email", ""),
            name=payload.get("name"),
            given_name=payload.get("given_name"),
            family_name=payload.get("family_name"),
            preferred_username=payload.get("preferred_username"),
            roles=payload.get("roles", []),
            exp=payload.get("exp"),
            iss=payload.get("iss")
        )
        return user_info

    except Exception as e:
        logger.error(f"Error creating user info from token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user information in token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_admin_user(user: UserInfo = Depends(get_current_user)) -> UserInfo:
    """Check if user has admin role"""
    if not user.is_admin:
        logger.warning(f"User {user.email} attempted to access admin endpoint without admin role")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    return user

# Function to extract token from request


def extract_token_from_request(request: Request) -> Optional[str]:
    """Extract JWT token from Authorization header"""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.replace("Bearer ", "")
    return None

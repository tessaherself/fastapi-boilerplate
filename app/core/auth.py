import httpx
from typing import Optional, Any
from fastapi import HTTPException, status, Request
from pydantic import BaseModel, Field
from fastapi.security import OAuth2AuthorizationCodeBearer
from jose import jwt, JWTError, ExpiredSignatureError
from app.core.settings import settings
from app.utils.logging_utils import CustomLogger

logger = CustomLogger(__name__)

# OAuth2 scheme for Swagger UI integration - using PKCE
oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/authorize",
    tokenUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/token",
    refreshUrl=f"{settings.ZITADEL_DOMAIN}/oauth/v2/token",
    scopes={
        "openid": "OpenID Connect",
        "profile": "User profile information",
        "email": "User email address",
        "offline_access": "Offline access (refresh token)"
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
    updated_at: Optional[int] = Field(None, description="Last update timestamp")
    roles: list[dict] = Field([], description="User roles on project", alias="urn:zitadel:iam:org:project:roles")

    @property
    def is_admin(self) -> bool:
        """Check if user has admin role"""
        return "admin" in self.roles or settings.ADMIN_ROLE in self.roles


async def validate_token(token: str) -> dict[str, Any]:
    """Validate JWT token from Zitadel"""
    try:
        # For production, implement proper JWT validation with JWKS
        # This simplified version works for development
        options = {
            "verify_signature": settings.VERIFY_JWT_SIGNATURE,
            "verify_aud": settings.VERIFY_JWT_AUDIENCE,
            "verify_exp": True
        }
        unverified_header = jwt.get_unverified_header(token)
        jwks = await get_jwks()
        rsa_key = find_rsa_key(jwks, unverified_header)
        # In production, fetch public key from Zitadel's JWKS endpoint
        payload = jwt.decode(
            token=token,
            key=rsa_key,
            options=options,
            audience=settings.ZITADEL_CLIENT_ID if settings.VERIFY_JWT_AUDIENCE else None,
            algorithms=["RS256"]
        )

        logger.debug(f"Token validated successfully: {payload.get('sub')}")
        return payload

    except ExpiredSignatureError:
        logger.warning("Token has expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as e:
        logger.error(f"JWT error validating token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        logger.error(f"Unexpected error validating token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication error",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(request: Request) -> UserInfo:
    token = extract_token_from_request(request)
    logger.debug(f"Token received: {token}")
    """Get current user from token"""
    await validate_token(token)

    # call the userinfo endpoint to get user information

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{settings.ZITADEL_DOMAIN}/oidc/v1/userinfo",
            headers={"Authorization": f"Bearer {token}"}
        )
        response.raise_for_status()

    payload = response.json()

    print(f"Payload: {payload}")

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


def extract_token_from_request(request: Request) -> Optional[str]:
    """Extract JWT token from Authorization header"""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.replace("Bearer ", "")
    return None


async def get_jwks() -> dict:
    """
    Fetch the JWKS (JSON Web Key Set) from the provided JWKS URI.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(settings.ZITADEL_DOMAIN + "/oauth/v2/keys")
        response.raise_for_status()  # Raises an error for HTTP errors
        return response.json()


def find_rsa_key(jwks: dict[str, Any], unverified_header: dict[str, Any]):
    try:
        if not jwks.get("keys"):
            logger.error("JWKS does not contain 'keys' field or it is empty.")
            return None

        key_count = len(jwks["keys"])
        available_kids = [key.get("kid") for key in jwks["keys"] if key.get("kid") is not None]
        searched_kid = unverified_header.get("kid")

        if not searched_kid:
            logger.error("Unverified header does not contain 'kid'.")
            return None

        for key in jwks["keys"]:
            if key.get("kid") == searched_kid:
                return {
                    "kty": key["kty"],
                    "kid": key["kid"],
                    "use": key["use"],
                    "n": key["n"],
                    "e": key["e"]
                }

        # If the function reaches this point, no matching key was found
        logger.error(f"Failed to find matching RSA key in JWKS for 'kid': {searched_kid}. "
                     "Your session might have expired."
                     f"Checked {key_count} keys. Available 'kid's: {', '.join(available_kids)}")
    except Exception as e:
        logger.error(f"Unexpected error when finding RSA key in JWKS: {e}")

    return None

from pydantic import BaseModel
from fastapi import HTTPException, Security
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from app.core.settings import settings
import secrets
from app.utils.logging_utils import CustomLogger as CustomLogger

basic_auth_scheme = HTTPBasic(
    description="Basic auth for user",
    scheme_name="user_auth"
)

logger = CustomLogger(__name__)


class BasicUserInfo(BaseModel):
    email: str

    # ToDo:
    # - Save user information in the database
    # - Add the following fields to the BasicUserInfo model

    # full_name: Optional[str] = None
    # disabled: Optional[bool] = None
    # is_superuser: Optional[bool] = None


def verify_admin_auth(
    credentials: HTTPBasicCredentials = Security(basic_auth_scheme)
) -> BasicUserInfo:
    is_correct_username = secrets.compare_digest(
        credentials.username.encode("utf8"),
        settings.BASIC_AUTH_ADMIN_USERNAME.encode("utf8")
    )
    is_correct_password = secrets.compare_digest(
        credentials.password.encode("utf8"),
        settings.BASIC_AUTH_ADMIN_PASSWORD.encode("utf8")
    )

    if not (is_correct_username and is_correct_password):
        logger.warning(
            f"admin credentials do not match -> is_correct_username {is_correct_username}; "
            f"is_correct_password {is_correct_password}"
        )
        raise HTTPException(
            status_code=401,
            detail="Invalid admin credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

    return BasicUserInfo(email=credentials.username)


def get_user_from_basic_auth(
    credentials: HTTPBasicCredentials = Security(basic_auth_scheme)
) -> BasicUserInfo:
    is_correct_username = secrets.compare_digest(
        credentials.username.encode("utf8"),
        settings.BASIC_AUTH_USERNAME.encode("utf8")
    )
    is_correct_password = secrets.compare_digest(
        credentials.password.encode("utf8"),
        settings.BASIC_AUTH_PASSWORD.encode("utf8")
    )

    if not (is_correct_username and is_correct_password):
        try:
            verify_admin_auth(credentials)
            return BasicUserInfo(email=credentials.username)
        except Exception:
            pass
        logger.warning(
            f"User credentials do not match -> is_correct_username {is_correct_username}; "
            f"is_correct_password {is_correct_password}")
        raise HTTPException(
            status_code=401,
            detail="Invalid user credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return BasicUserInfo(email=credentials.username)

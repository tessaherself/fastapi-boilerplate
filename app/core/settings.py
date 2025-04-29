# app/core/settings.py
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional, Dict, Any
from enum import Enum


class EnvironmentType(str, Enum):
    """Valid environment types for the application."""
    LOCAL = "local"
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """
    Application settings and configuration.

    This class manages all configuration settings for the application, loaded from
    environment variables or .env file. It uses Pydantic for validation and type checking.

    Attributes are grouped by functionality for better organization.
    """

    # General Application Settings
    """Name of the project, used in documentation and logging."""
    PROJECT_NAME: str = "[Project Name]"
    SELF_URL: str

    """
    Deployment environment.
    Controls various environment-specific behaviors and safety measures.
    """
    CURRENT_ENVIRONMENT: EnvironmentType = EnvironmentType.LOCAL

    # Zitadel OAuth Settings
    """Zitadel domain URL without trailing slash"""
    ZITADEL_DOMAIN: str

    """Client ID for Zitadel application"""
    ZITADEL_CLIENT_ID: str

    """Redirect URI for OAuth flow"""
    OAUTH_REDIRECT_PATH: str

    """Admin role name in Zitadel"""
    ADMIN_ROLE: str = "admin"

    """Whether to verify JWT signature (should be True in production)"""
    VERIFY_JWT_SIGNATURE: bool = True

    """Whether to verify JWT audience (client_id)"""
    VERIFY_JWT_AUDIENCE: bool = True

    """List of allowed CORS origins"""
    ALLOWED_ORIGINS: list[str] = []

    # Mongo DB

    """
    MongoDB connection string.
    Format: mongodb://[username:password@]host[:port][/database]
    """
    MONGO_CONNECTION_STRING: str

    """
    MongoDB if in the mongo db connection certifi.where() should be used.
    Defaults to False.
    """
    MONGO_CERTIFI_OPTION: bool = False

    """MongoDB database name to use."""
    MONGO_DB_NAME: str

    """If you want to use the MongoDB vector search feature"""
    VECTOR_STORE_COLLECTION: str | None = None
    ATLAS_VECTOR_SEARCH_INDEX_NAME: str | None = None
    ATLAS_VECTOR_SEARCH_SCORE_FN: str | None = None

    # LLM (Language Model) Settings
    """AWS region for the Bedrock model."""
    AWS_REGION: str = "eu-central-1"
    """Name of the AWS Bedrock model to use for embeddings."""

    # Server Settings
    PORT: Optional[int] = 8000
    """Port number for the FastAPI server. Defaults to 8000."""

    # Monitoring and Observability
    SENTRY_DSN: Optional[str] = None
    """
    Optional Sentry DSN for error tracking.
    If not provided, Sentry integration will be disabled.
    """

    # Additional Settings
    """Logging level. Defaults to 'INFO'."""
    LOG_LEVEL: str = "INFO"

    """Enable debug mode. Defaults to False."""
    DEBUG: bool = False

    """Number of worker processes. Defaults to 1."""
    WORKERS: int = 1

    class Config:
        """Pydantic model configuration."""
        env_file = ".env"
        extra = "ignore"
        use_enum_values = True

    def get_required_settings(self) -> Dict[str, Any]:
        """
        Get a dictionary of all required settings and their current values.
        Useful for validation and documentation.
        """
        return {
            field: getattr(self, field)
            for field in self.__fields__
            if self.__fields__[field].required
        }

    def validate_environment(self) -> None:
        """
        Validate environment-specific settings.
        Raises ValueError if validation fails.
        """
        if self.CURRENT_ENVIRONMENT == EnvironmentType.PRODUCTION:
            if not self.SENTRY_DSN:
                raise ValueError(
                    "Sentry DSN is required in production environment")
            if self.DEBUG:
                raise ValueError(
                    "Debug mode should not be enabled in production")

    @field_validator("VERIFY_JWT_AUDIENCE", "VERIFY_JWT_SIGNATURE", "DEBUG", mode="before")
    def validate_boolean(cls, value, info):
        """Ensure boolean fields are validated with fallbacks."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.lower() in {"true", "1", "yes"}:
            return True
        if isinstance(value, str) and value.lower() in {"false", "0", "no"}:
            return False

        print(f"Invalid boolean value '{value}' for field '{info.field_name}'. Falling back to default.")
        return False

    @field_validator("PORT", mode="before")
    def validate_integer(cls, value):
        """Ensure integer fields fallback to defaults if invalid."""
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    @field_validator("ALLOWED_ORIGINS", mode="before")
    def validate_allowed_origins(cls, value):
        """Ensure allowed origins are a list of strings."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


settings = Settings()

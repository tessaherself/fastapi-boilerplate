# app/core/settings.py
from pydantic_settings import BaseSettings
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

    # Authentication Settings
    BASIC_AUTH_USERNAME: str = "germanedge"
    """Username for basic authentication."""

    BASIC_AUTH_PASSWORD: str
    """Password for basic authentication."""

    BASIC_AUTH_ADMIN_USERNAME: str = "germanedge"
    """Username for basic authentication on admin endpoints."""

    BASIC_AUTH_ADMIN_PASSWORD: str
    """Password for basic authentication on admin endpoints."""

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


settings = Settings()

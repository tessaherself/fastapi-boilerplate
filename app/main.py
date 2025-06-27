# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.utils.logging_utils import CustomLogger, setup_logging
import os
from typing import AsyncGenerator
import sentry_sdk

from app.core.settings import settings
from app.core.route_register import RouterRegistry
from app.core.dev_startup_message import create_startup_message

# Define OAuth2 scopes and configuration centrally
OAUTH2_SCOPES = {
    "openid": "OpenID Connect",
    "profile": "User profile information",
    "email": "User email address",
    "offline_access": "Offline access (refresh token)"
}

# OAuth2 configuration variables
OAUTH2_AUTH_URL = f"{settings.ZITADEL_DOMAIN}/oauth/v2/authorize"
OAUTH2_TOKEN_URL = f"{settings.ZITADEL_DOMAIN}/oauth/v2/token"
OAUTH2_REDIRECT_PATH = "/docs/oauth2-redirect"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Handle application startup and shutdown events."""
    logger = CustomLogger("FastAPI")

    settings.validate_environment()

    # Startup
    try:
        logger.info(
            f"Starting {settings.PROJECT_NAME} in {settings.CURRENT_ENVIRONMENT} environment"
        )

        # Initialize Sentry if configured
        if settings.SENTRY_DSN:
            sentry_sdk.init(
                dsn=settings.SENTRY_DSN,
                traces_sample_rate=1.0,
                profiles_sample_rate=1.0,
                environment=settings.CURRENT_ENVIRONMENT,
            )
            logger.info("Sentry initialized successfully")

        create_startup_message()

        logger.info("Application startup complete")
    except Exception as e:
        logger.error(f"Startup failed: {str(e)}")
        raise e

    yield  # Application runs here

    # Shutdown
    try:
        logger.info("Shutting down application")
        # Add cleanup code here
        logger.info("Application shutdown complete")
    except Exception as e:
        logger.error(f"Shutdown failed: {str(e)}")
        raise e


def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""
    # Setup logging first
    setup_logging()
    logger = CustomLogger("FastAPI")
    logger.info("Starting application")

    if os.path.exists(".env"):
        logger.info(f".env file found; {sum(1 for _ in open('.env'))} lines")
    else:
        logger.warning(".env file not found in current directory")

    # Create FastAPI instance with custom documentation URLs
    app = FastAPI(
        title=settings.PROJECT_NAME,
        lifespan=lifespan,
        docs_url=None if settings.CURRENT_ENVIRONMENT != "local" else "/docs",
        redoc_url=None if settings.CURRENT_ENVIRONMENT != "local" else "/redoc",
        swagger_ui_oauth2_redirect_url=OAUTH2_REDIRECT_PATH,
        swagger_ui_init_oauth={
            "clientId": settings.ZITADEL_CLIENT_ID,  # Fixed client ID
            "usePkceWithAuthorizationCodeGrant": True,  # Enforce PKCE
            "scopes": " ".join(OAUTH2_SCOPES.keys()),
            "useBasicAuthenticationWithAccessCodeGrant": False  # Don't use client secret
        },
        swagger_ui_parameters={
            "docExpansion": "none",  # Collapse all sections by default
            "withCredentials": True,
            "persistAuthorization": True,
        },
    )

    # Configure CORS
    if settings.ALLOWED_ORIGINS:
        try:
            app.add_middleware(
                CORSMiddleware,
                allow_origins=settings.ALLOWED_ORIGINS,
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )
            logger.info(f"CORS middleware configured with origins: {settings.ALLOWED_ORIGINS}")
        except Exception as e:
            logger.error(f"Failed to configure CORS: {str(e)}")
            raise e

    # Register routes
    try:
        registry = RouterRegistry(app)
        registry.setup()
        logger.info("Route registry setup complete")
    except Exception as e:
        logger.error(f"Failed to setup route registry: {str(e)}")
        raise e

    return app


# Create the application instance
app = create_application()

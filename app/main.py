# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from contextlib import asynccontextmanager

import os
from typing import AsyncGenerator
import sentry_sdk

from app.core.settings import settings
from app.core.route_register import RouterRegistry
from app.utils.logging_utils import CustomLogger, setup_logging
from app.core.dev_startup_message import create_startup_message
from app.db.connect import (
    MongoDBConnection,
    SITE_COLLECTION,
    VECTOR_INDEX_NAME,
    VECTOR_SEARCH_FN
)
from app.db.create_index import create_vector_search_index_if_not_exists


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

    db = MongoDBConnection().get_database()

    create_vector_search_index_if_not_exists(
        collection=db[SITE_COLLECTION],
        index_name=VECTOR_INDEX_NAME,
        similarity=VECTOR_SEARCH_FN
    )

    yield  # Application runs here

    # Shutdown
    try:
        logger.info("Shutting down application")
        # Add cleanup code here
        logger.info("Application shutdown complete")
    except Exception as e:
        logger.error(f"Shutdown failed: {str(e)}")
        raise e


def create_custom_openapi(app: FastAPI):
    """Generate custom OpenAPI schema with OAuth2 security configuration.

    This function configures the OpenAPI schema to use a fixed client ID with PKCE flow.
    """
    def custom_openapi():
        logger = CustomLogger("OpenAPI")

        if app.openapi_schema:
            return app.openapi_schema

        openapi_schema = get_openapi(
            title=settings.PROJECT_NAME,
            version=getattr(settings, "VERSION", "1.0.0"),
            description=(
                f"🚀 {settings.PROJECT_NAME} is an AI-powered FastAPI application that analyzes and maps " +
                "relationships between all subsites of a customer domain."
            ),
            routes=app.routes,
        )

        # Configure OAuth2 security scheme with PKCE
        openapi_schema["components"] = openapi_schema.get("components", {})
        openapi_schema["components"]["securitySchemes"] = {
            "oauth2": {
                "type": "oauth2",
                "flows": {
                    "authorizationCode": {
                        "authorizationUrl": OAUTH2_AUTH_URL,
                        "tokenUrl": OAUTH2_TOKEN_URL,
                        "scopes": OAUTH2_SCOPES
                    }
                }
            }
        }

        # Apply security globally to all endpoints
        openapi_schema["security"] = [{"oauth2": list(OAUTH2_SCOPES.keys())}]

        app.openapi_schema = openapi_schema
        logger.info("Custom OpenAPI schema with OAuth2 PKCE configured")
        return app.openapi_schema

    return custom_openapi


def setup_swagger_ui(app: FastAPI):
    """Configure custom Swagger UI with OAuth2 PKCE and fixed client ID.

    This function overrides default Swagger UI endpoints to use a fixed client ID
    and enforce PKCE flow without client secret.
    """
    redirect_path = "/docs/oauth2-redirect"

    # Override the default docs endpoint
    @app.get("/docs", include_in_schema=False)
    async def custom_swagger_ui_html():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title=f"{app.title} - Swagger UI",
            oauth2_redirect_url=redirect_path,
            init_oauth={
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

    @app.get(redirect_path, include_in_schema=False)
    async def swagger_ui_redirect():
        return get_swagger_ui_oauth2_redirect_html()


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
        docs_url=None,  # Disable default docs to use our custom implementation
        redoc_url=None if settings.CURRENT_ENVIRONMENT != "local" else "/redoc",
    )

    # Configure custom OpenAPI schema
    app.openapi = create_custom_openapi(app)

    # Setup custom Swagger UI with OAuth2 PKCE
    setup_swagger_ui(app)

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

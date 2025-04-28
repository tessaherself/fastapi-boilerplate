# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.utils.logging_utils import CustomLogger
from app.utils.logging_utils import setup_logging
import os
from typing import AsyncGenerator
import sentry_sdk
# from app.db.connect import MongoDBConnection

from app.core.settings import settings
from app.core.route_register import RouterRegistry
from app.core.dev_startup_message import create_startup_message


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

        logger.info("Application startup complete")

        if settings.CURRENT_ENVIRONMENT != "production":
            create_startup_message()

    except Exception as e:
        logger.error(f"Startup failed: {str(e)}")
        raise e

    # if embeddings collection does not exist, create it

    # Here an Example from an AI Project

    #    db = MongoDBConnection().get_database()
    #
    #    if VECTOR_STORE_COLLECTION not in db.list_collection_names():
    #        db.create_collection(VECTOR_STORE_COLLECTION)
    #        logger.info(f"Created collection {VECTOR_STORE_COLLECTION}")
    #    else:
    #        logger.info(f"Verified collection {VECTOR_STORE_COLLECTION} exists")
    #    if FILE_COLLECTION not in db.list_collection_names():
    #        db.create_collection(FILE_COLLECTION)
    #        logger.info(f"Created collection {FILE_COLLECTION}")
    #    else:
    #        logger.info(f"Verified collection {FILE_COLLECTION} exists")
    #
    #    embeddings_collection = db[VECTOR_STORE_COLLECTION]
    #    create_vector_search_index_if_not_exists(embeddings_collection, ATLAS_VECTOR_SEARCH_INDEX_NAME)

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
        logger.error(".env file not found in current directory")

    # Create FastAPI instance
    app = FastAPI(
        title=settings.PROJECT_NAME,
        lifespan=lifespan,
        docs_url=None if settings.CURRENT_ENVIRONMENT != "local" else "/docs",
        redoc_url=None if settings.CURRENT_ENVIRONMENT != "local" else "/redoc",
    )

    # Setup CORS
    if settings.ALLOWED_ORIGINS:
        try:
            app.add_middleware(
                CORSMiddleware,
                allow_origins=settings.ALLOWED_ORIGINS,
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )
            logger.info("CORS middleware configured")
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

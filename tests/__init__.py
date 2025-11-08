"""
Global pytest configuration and fixtures.

This file mocks the Settings class to prevent Pydantic validation errors
during test collection and execution.
"""

from unittest.mock import MagicMock
import sys
from types import ModuleType
from enum import Enum


class EnvironmentType(str, Enum):
    """Valid environment types for the application."""

    LOCAL = "local"
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


# Create a mock settings object with realistic test values
mock_settings = MagicMock()
mock_settings.SELF_URL = "http://localhost:8000"
mock_settings.ZITADEL_DOMAIN = "test.zitadel.cloud"
mock_settings.ZITADEL_CLIENT_ID = "test-client-id"
mock_settings.MONGO_CONNECTION_STRING = "mongodb://localhost:27017"
mock_settings.MONGO_DB_NAME = "test_db"
mock_settings.ENVIRONMENT = EnvironmentType.LOCAL


def create_mock_settings_module(name) -> ModuleType:
    """Create a complete mock of the app.settings module."""
    mock_module = ModuleType(name)
    mock_module.EnvironmentType = EnvironmentType
    mock_module.Settings = MagicMock(return_value=mock_settings)
    mock_module.settings = mock_settings
    return mock_module


# Apply the mock module immediately when tests/__init__.py is imported
name = "app.config.settings_file"
sys.modules[name] = create_mock_settings_module(name)

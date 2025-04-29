from threading import Lock
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, OperationFailure
from app.core.settings import settings
from app.utils.logging_utils import CustomLogger as CustomLogger
from urllib.parse import urlparse

logger = CustomLogger(__name__)


BRAND_COLLECTION = "brands"
SITE_COLLECTION = "sites"


class MongoDBConnection:
    _instance = None
    _lock = Lock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:  # Ensure thread-safe initialization
                if not cls._instance:  # Double-checked locking
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "_initialized"):
            self._initialized = True
            self._client = None
            self.connect()

    def connect(self):
        try:
            connection_string = settings.MONGO_CONNECTION_STRING

            # Validate connection string format
            if not connection_string.startswith(('mongodb://', 'mongodb+srv://')):
                raise ValueError("Invalid MongoDB connection string format")

            # Parse connection string to check if auth database is specified
            parsed = urlparse(connection_string)
            if 'authSource' not in parsed.query and 'admin' not in connection_string:
                # Append authSource if not present
                separator = '&' if '?' in connection_string else '?'
                connection_string = f"{connection_string}{separator}authSource=admin"

            # Initialize client with proper SSL configuration

            client_options = {
                "serverSelectionTimeoutMS": 5000,
                "retryWrites": True,
            }
            logger.info(f"Connecting to MongoDB with string: {connection_string}")
            self._client = MongoClient(
                connection_string,
                **client_options
            )

            # Verify connection and authentication
            self._client.admin.command('ping')
            logger.info("Successfully connected to MongoDB")

        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {str(e)}")
            raise
        except OperationFailure as e:
            logger.error(f"Authentication failed: {str(e)}")
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error while connecting to MongoDB: {str(e)}")
            raise

    def get_database(self):
        if not self._client:
            self.connect()
        return self._client[settings.MONGO_DB_NAME]

    def get_client(self):
        return self._client

    def close(self):
        if self._client:
            self._client.close()
            self._client = None

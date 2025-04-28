from functools import wraps
from typing import Callable, Dict, Any, TypeVar, ParamSpec, Optional
import uuid
import psutil
from datetime import datetime, timezone
import sentry_sdk
import logging
from contextvars import ContextVar
from app.core.settings import settings
import sys
import platform

P = ParamSpec('P')
T = TypeVar('T')

# Context variable for trace ID
current_trace_id: ContextVar[str] = ContextVar('current_trace_id')


class CustomFormatter(logging.Formatter):
    """Custom formatter that includes metadata with each log entry."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with additional metadata."""
        # Add default metadata
        metadata = {
            'timestamp': self.formatTime(record),
            'app_name': settings.PROJECT_NAME,
            'environment': settings.CURRENT_ENVIRONMENT,
            'hostname': platform.node(),
            'level': record.levelname,
            'message': record.getMessage()
        }

        # Add extra fields if they exist
        if hasattr(record, 'extras'):
            metadata.update(record.extras)

        # Create formatted string
        return f"[{metadata['timestamp']}] {metadata['level']} - {metadata['app_name']} - {metadata['message']}"


def setup_logging() -> None:
    """Configure application-wide logging with custom formatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(CustomFormatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    ))

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(handler)


class CustomLogger:
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)

    def _log(self, level: int, message: str, *args, exc_info: Optional[Exception] = None, **kwargs) -> None:
        """Internal method to handle logging with trace ID"""
        trace_id = current_trace_id.get(None)  # Get None if no trace_id set
        if trace_id is None:
            trace_id = str(uuid.uuid4())  # Generate a new trace ID if not set

        self.logger.log(
            level,
            message,
            *args,
            extra={'trace_id': trace_id},
            exc_info=exc_info if exc_info else None
        )

    def error(self, message: str, exc_info: Optional[Exception] = None,
              *args: Any, **kwargs: Any) -> None:
        self._log(logging.ERROR, message, *args, exc_info=exc_info, **kwargs)

    def info(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.INFO, message, *args, **kwargs)

    def debug(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.DEBUG, message, *args, **kwargs)

    def warning(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.WARNING, message, *args, **kwargs)

    # Define the custom logging function
    def log_memory_usage(self, message: str = None) -> None:
        memory = psutil.virtual_memory()
        if message:
            self.info(f"@{message}: Memory usage - Total: {memory.total / (1024 ** 3):.2f} GB "
                      f"Available: {memory.available / (1024 ** 3):.2f} GB, "
                      f"Used: {memory.used / (1024 ** 3):.2f} GB, "
                      f"Percent: {memory.percent}%")
        else:
            self.info(f"Memory usage - Total: {memory.total / (1024 ** 3):.2f} GB "
                      f"Available: {memory.available / (1024 ** 3):.2f} GB, "
                      f"Used: {memory.used / (1024 ** 3):.2f} GB, "
                      f"Percent: {memory.percent}%")


class ErrorResponse:
    def __init__(self, message: str, trace_id: str = None, timestamp: str = None):
        self.message = message
        self.trace_id = trace_id
        self.timestamp = timestamp

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message": self.message,
            "trace_id": self.trace_id,
            "timestamp": self.timestamp
        }


def with_error_handling(func: Callable[P, T]) -> Callable[P, T]:
    @wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        # Generate trace ID and timestamp
        trace_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc).isoformat()

        # Set trace_id in context
        current_trace_id.set(trace_id)

        # Set trace ID in Sentry scope
        if settings.SENTRY_DSN:
            with sentry_sdk.configure_scope() as scope:
                scope.set_tag("trace_id", trace_id)

        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger = getattr(args[0], 'logger', CustomLogger(__name__))
            error_msg = f"Error in {func.__name__}: {str(e)}"

            # Log with trace ID and timestamp
            logger.error(error_msg, extra={
                "trace_id": trace_id,
                "timestamp": timestamp
            }, exc_info=e)

            # Capture exception in Sentry with trace ID
            if settings.SENTRY_DSN:
                sentry_sdk.capture_exception(e)

            return ErrorResponse(
                message="An error occurred while processing your request",
                trace_id=trace_id,
                timestamp=timestamp
            ).to_dict()

    return wrapper

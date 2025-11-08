from functools import wraps
from typing import Callable, Dict, Any, TypeVar, ParamSpec, Optional
import uuid
import psutil
from datetime import datetime, timezone
import sentry_sdk
import logging
from contextvars import ContextVar
import sys
import platform
import re

from .settings_file import settings


P = ParamSpec("P")
T = TypeVar("T")

# Context variable for trace ID
current_trace_id: ContextVar[str] = ContextVar("current_trace_id")

# ANSI escape codes for text formatting
ANSI_CODES = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "italic": "\033[3m",
    "underline": "\033[4m",
    "strikethrough": "\033[9m",
    "grey": "\033[90m",
}


def apply_markup_to_message(msg: str, enable_ansi: bool = True) -> str:
    """
    Apply lightweight markup formatting to log messages.

    Supported markup:
    - *text* -> bold
    - ~text~ -> strikethrough
    - \\* -> literal asterisk (escape)
    - \\_ -> literal underscore (escape)
    - \\~ -> literal tilde (escape)

    Italic is not supported as _ is commonly used in variable names.

    Args:
        msg: The message string to format
        enable_ansi: Whether to apply ANSI codes (False strips markup)

    Returns:
        Formatted message string with ANSI codes or plain text
    """
    if not msg:
        return msg

    # Handle escape sequences first (convert \\* to a placeholder)
    escape_placeholders = {}
    escape_counter = 0

    # Replace escaped chars with unique placeholders
    for char in ["*", "_", "~"]:
        escaped = f"\\{char}"
        while escaped in msg:
            placeholder = f"__ESC_{escape_counter}__"
            msg = msg.replace(escaped, placeholder, 1)
            escape_placeholders[placeholder] = char
            escape_counter += 1

    if enable_ansi:
        # Apply markup formatting with ANSI codes
        # Bold: *text*
        msg = re.sub(r"\*([^*]+)\*", f"{ANSI_CODES['bold']}\\1{ANSI_CODES['reset']}", msg)
        # Italic: _text_
        # msg = re.sub(r'_([^_]+)_', f"{ANSI_CODES['italic']}\\1{ANSI_CODES['reset']}", msg)
        # Strikethrough: ~text~
        msg = re.sub(r"~([^~]+)~", f"{ANSI_CODES['strikethrough']}\\1{ANSI_CODES['reset']}", msg)
    else:
        # Strip markup formatting
        msg = re.sub(r"\*([^*]+)\*", "\\1", msg)
        msg = re.sub(r"_([^_]+)_", "\\1", msg)
        msg = re.sub(r"~([^~]+)~", "\\1", msg)

    # Restore escaped characters
    for placeholder, char in escape_placeholders.items():
        msg = msg.replace(placeholder, char)

    return msg


class CustomFormatter(logging.Formatter):
    """Custom formatter that includes metadata with each log entry."""

    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",  # Cyan
        "INFO": "\033[32m",  # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",  # Red
        "CRITICAL": "\033[35m",  # Magenta
        "RESET": "\033[0m",  # Reset
        "BOLD": "\033[1m",  # Bold
        "DIM": "\033[2m",  # Dim
        "GREY": "\033[90m",  # Grey
        "ITALIC": "\033[3m",  # Italic (cursive)
    }

    # Level-specific emojis and formatting
    LEVEL_STYLES = {
        "DEBUG": {"emoji": "🔍", "color": "DEBUG"},
        "INFO": {"emoji": "💡", "color": "INFO"},
        "WARNING": {"emoji": "⚠️", "color": "WARNING"},
        "ERROR": {"emoji": "🚨", "color": "ERROR"},
        "CRITICAL": {"emoji": "🚨", "color": "CRITICAL"},
    }

    # Source-specific styling (overrides level styling)
    SOURCE_STYLES = {
        "httpx": {"emoji": "🌐", "color": "GREY", "italic": True},
        "urllib3": {"emoji": "🌐", "color": "GREY", "italic": True},
        "requests": {"emoji": "🌐", "color": "GREY", "italic": True},
        "aiohttp": {"emoji": "🌐", "color": "GREY", "italic": True},
    }

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with additional metadata, colors, and emojis."""
        # Add default metadata
        metadata = {
            "timestamp": self.formatTime(record),
            "app_name": settings.PROJECT_NAME,
            "environment": settings.CURRENT_ENVIRONMENT,
            "hostname": platform.node(),
            "level": record.levelname,
            "location": record.name,
            "message": record.getMessage(),
        }

        # Add extra fields if they exist
        if hasattr(record, "extras"):
            metadata.update(record.extras)

        # Check for source-specific styling first
        logger_name = record.name.lower()
        source_style = None

        # Check if any source style matches the logger name
        for source_key, style in self.SOURCE_STYLES.items():
            if source_key in logger_name:
                source_style = style
                break

        # Use source-specific styling if found, otherwise use level styling
        if source_style:
            style = source_style
        else:
            style = self.LEVEL_STYLES.get(record.levelname, {"emoji": "📝", "color": "INFO"})

        # Format with colors and emojis
        color = self.COLORS.get(style["color"], "")
        emoji = style["emoji"]
        reset = self.COLORS["RESET"]
        bold = self.COLORS["BOLD"]
        dim = self.COLORS["DIM"]
        italic = self.COLORS["ITALIC"] if style.get("italic", False) else ""

        # Create beautifully formatted string with proper alignment
        timestamp = f"{dim}[{metadata['timestamp']}]{reset}"

        # Apply italic styling if specified for source
        if style.get("italic", False):
            level_part = f"{emoji} {color}{italic}{metadata['level']:<8}{reset}"
            location_part = f"{dim}{italic}({metadata['location']:<30}){reset}"
            message_style = f"{color}{italic}"
        else:
            level_part = f"{emoji} {color}{bold}{metadata['level']:<8}{reset}"
            location_part = f"{dim}({metadata['location']:<30}){reset}"
            message_style = ""

        # Apply markup formatting to the message
        raw_message = metadata["message"]

        # Check if output is a TTY (enable ANSI for terminal, strip for files)
        enable_ansi = getattr(sys.stdout, "isatty", lambda: True)()

        # Apply our markup parser
        formatted_message = apply_markup_to_message(raw_message, enable_ansi)

        # Handle multiline messages with proper indentation
        if "\n" in formatted_message:
            lines = formatted_message.split("\n")
            first_line = lines[0]
            remaining_lines = lines[1:]

            # Indent continuation lines to align with the message start
            indent = " " * 73  # Adjust based on your timestamp + level + location width
            indented_remaining = "\n".join(indent + line for line in remaining_lines)
            formatted_message = first_line + "\n" + indented_remaining

        # Apply message styling (including source-specific styles like httpx)
        styled_message = f"{message_style}{formatted_message}{reset}" if message_style else formatted_message
        formatted = f"{timestamp} {level_part} {location_part} → {styled_message}"

        return formatted


def setup_logging() -> None:
    """Configure application-wide logging with custom formatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        CustomFormatter(fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(handler)


class CustomLogger:
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
        self.emoji_prefix = ""

    def setLevel(self, level: int) -> None:
        self.logger.setLevel(level)

    def set_emoji(self, emoji: str) -> None:
        if emoji:
            self.emoji_prefix = f"{emoji} "
        else:
            self.emoji_prefix = ""

    def _log(
        self, level: int, message: str, *args, exc_info: Optional[Exception] = None, indent: int = 0, **kwargs
    ) -> None:
        """Internal method to handle logging with trace ID"""
        trace_id = current_trace_id.get(None)  # Get None if no trace_id set
        if trace_id is None:
            trace_id = str(uuid.uuid4())  # Generate a new trace ID if not set

        self.logger.log(
            level,
            f"{' ' * indent}{self.emoji_prefix}{message}",
            *args,
            extra={"trace_id": trace_id},
            exc_info=exc_info or None,
        )

    def error(self, message: str, exc_info: Optional[Exception] = None, *args: Any, **kwargs: Any) -> None:
        self._log(logging.ERROR, message, *args, exc_info=exc_info, **kwargs)

    def exception(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.ERROR, message, *args, exc_info=True, **kwargs)

    def info(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.INFO, message, *args, **kwargs)

    def debug(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.DEBUG, message, *args, **kwargs)

    def warning(self, message: str, *args: Any, **kwargs: Any) -> None:
        self._log(logging.WARNING, message, *args, **kwargs)

    def process_start(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log process start with rocket emoji"""
        self._log(logging.INFO, f"🚀 {message}", *args, **kwargs)

    def processing(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log ongoing processing with hourglass emoji"""
        self._log(logging.INFO, f"⏳ {message}", *args, **kwargs)

    def looping(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log looping operations with repeat emoji"""
        self._log(logging.INFO, f"🔁 {message}", *args, **kwargs)

    def objection(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log objections with raised hand emoji"""
        self._log(logging.INFO, f"✋ {message}", *args, **kwargs)

    def comment(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log comments with speech balloon emoji"""
        self._log(logging.INFO, f"💬 {message}", *args, **kwargs)

    # Enhanced logging methods with emojis and better formatting
    def process_complete(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log success messages with green checkmark"""
        self._log(logging.INFO, f"✅ {message}", *args, **kwargs)

    def success(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log process completion with party emoji"""
        self._log(logging.INFO, f"🎉 {message}", *args, **kwargs)

    def agent(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log entity detection with brain emoji"""
        self._log(logging.INFO, f"🧠 {message}", *args, **kwargs)

    def cleanup(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log cleanup operations with broom emoji"""
        self._log(logging.INFO, f"🧹 {message}", *args, **kwargs)

    def deleted(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log deletion operations with trash can emoji"""
        self._log(logging.INFO, f"🗑️  {message}", *args, **kwargs)

    # Define the custom logging function
    def log_memory_usage(self, message: str = None) -> None:
        memory = psutil.virtual_memory()

        # Choose emoji based on memory usage
        memory_emoji = "💾" if memory.percent < 70 else "⚠️" if memory.percent < 90 else "🚨"

        memory_info = (
            f"📊 Total: {memory.total / (1024 ** 3):.2f}GB | "
            f"✅ Available: {memory.available / (1024 ** 3):.2f}GB | "
            f"🔥 Used: {memory.used / (1024 ** 3):.2f}GB | "
            f"{memory_emoji} Usage: {memory.percent:.1f}%"
        )

        if message:
            self.info(f"📈 Memory Status @ {message}: {memory_info}")
        else:
            self.info(f"📈 Memory Status: {memory_info}")


class ErrorResponse:
    def __init__(self, message: str, trace_id: str = None, timestamp: str = None):
        self.message = message
        self.trace_id = trace_id
        self.timestamp = timestamp

    def to_dict(self) -> Dict[str, Any]:
        return {"message": self.message, "trace_id": self.trace_id, "timestamp": self.timestamp}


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
            logger = getattr(args[0], "logger", CustomLogger(__name__))
            error_msg = f"Error in {func.__name__}: {str(e)}"

            # Log with trace ID and timestamp
            logger.error(error_msg, extra={"trace_id": trace_id, "timestamp": timestamp}, exc_info=e)

            # Capture exception in Sentry with trace ID
            if settings.SENTRY_DSN:
                sentry_sdk.capture_exception(e)

            return ErrorResponse(
                message="An error occurred while processing your request", trace_id=trace_id, timestamp=timestamp
            ).to_dict()

    return wrapper

import platform
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich import box

from app.core.settings import settings
from app.core.route_register import BASE_PACKAGE

console = Console()


def create_startup_message() -> None:
    """Create a visually appealing startup message with all information in one panel."""
    # Create the main title
    title = Text()
    title.append("🚀 ", style="bright_yellow")
    title.append(f"{settings.PROJECT_NAME}", style="bold bright_blue")
    title.append(" is ready to roll!", style="bright_green")

    # Create main table
    table = Table(box=box.ROUNDED, show_header=False, padding=(0, 1), width=130)
    table.add_column("Key", style="bright_yellow", width=15)
    table.add_column("Value", style="bright_white")

    # Add separator function for visual grouping
    def add_separator():
        table.add_row("─" * 15, "─" * 40)

    # Add environment information
    table.add_row("Environment", settings.CURRENT_ENVIRONMENT)
    table.add_row("Main API URL", f"{settings.SELF_URL}/{BASE_PACKAGE.replace('.', '/')}")
    # Add documentation links for local environment
    if settings.CURRENT_ENVIRONMENT == "local":
        docs_url = f"{settings.SELF_URL}/docs"
        redoc_url = f"{settings.SELF_URL}/redoc"
        table.add_row("API Docs", f"[link={docs_url}]{docs_url}[/link]")
        table.add_row("ReDoc", f"[link={redoc_url}]{redoc_url}[/link]")

    # Add separator before system info
    add_separator()

    add_separator()

    if settings.ATLAS_VECTOR_SEARCH_INDEX_NAME:
        # Log what Vector Search Index is being used
        table.add_row("Atlas Vector Search Index",
                      settings.ATLAS_VECTOR_SEARCH_INDEX_NAME)
    if settings.ATLAS_VECTOR_SEARCH_SCORE_FN:
        table.add_row("Atlas Vector Search Score Function",
                      settings.ATLAS_VECTOR_SEARCH_SCORE_FN)

    # Log what MongoDB collection is being used
    table.add_row("MongoDB Database", settings.MONGO_DB_NAME)

    # Add system information
    table.add_row("Platform", platform.platform())
    table.add_row("Python Version", platform.python_version())
    if getattr(settings, 'VERSION', None):
        table.add_row("App Version", settings.VERSION)

    # Create the panel with all information
    panel = Panel(
        table,
        title=title,
        subtitle="[bright_yellow]Press Ctrl+C to shut down[/bright_yellow]",
        border_style="bright_blue",
        padding=(1, 2)
    )

    # Print everything with some spacing
    console.print("\n")
    console.print(panel)
    console.print("\n")

# Rest of the FastAPI application code remains the same...

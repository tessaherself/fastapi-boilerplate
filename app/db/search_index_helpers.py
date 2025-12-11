from pymongo.collection import Collection
from pymongo.errors import OperationFailure, ServerSelectionTimeoutError
from pymongo.operations import SearchIndexModel

from app.config import CustomLogger, settings

# Configure logging
logger = CustomLogger(__name__)


def vector_search_index_template(
    index_name: str,
    similarity: str = "cosine",
    path: str = "vector",
    filter_fields: list[str] = [],
) -> bool:
    """
    Creates a vector search index with error handling.

    Args:
        collection: MongoDB collection
        index_name: Name of the index to create
        similarity: Similarity metric to use (default: cosine)

    Returns:
        bool: True if index was created successfully, False otherwise
    """
    filter_dicts = [{"type": "filter", "path": field} for field in filter_fields]

    return SearchIndexModel(
        definition={
            "fields": [
                {
                    "type": "vector",
                    "path": path,
                    "numDimensions": settings.EMBEDDING_DIMENSIONS,
                    "similarity": similarity,
                }
            ]
            + filter_dicts,
        },
        name=index_name,
        type="vectorSearch",
    )


def search_index_template(
    index_name: str,
    filter_fields_with_type: list[
        tuple[str, str]
    ] = [],  # tuples of (field_name, field_type)
    value_paths: list[str] = ["embedded_value"],
    value_types: list[str] = ["string"],
    analyzers: list[str | None] | None = [None],
    stored_fields: list[str] = [],
) -> SearchIndexModel:
    """
    Creates a basic search index template.
    Args:
        index_name: Name of the index to create
        value_paths: List of paths to index
        value_types: List of types corresponding to the paths
        analyzers: List of analyzers corresponding to the paths
    """
    assert len(value_paths) == len(value_types), (
        "lengths of value_paths and value_types must match"
    )
    if analyzers is None:
        analyzers = [None] * len(value_paths)
    assert len(value_paths) == len(analyzers), (
        "if analyzers is provided, its length must match value_paths"
    )

    if not stored_fields:
        stored_fields = [
            "entity_id",
            "entity_type",
        ]

    fields = {}
    for path, value_type, analyzer in zip(value_paths, value_types, analyzers):
        field = {
            "type": value_type,
            "analyzer": analyzer or "lucene.standard",
        }
        fields[path] = field

    for filter_field in filter_fields_with_type:
        field_name, field_type = filter_field
        fields[field_name] = {
            "type": field_type,
        }

    return SearchIndexModel(
        definition={
            "mappings": {
                "dynamic": False,
                "fields": fields,
            },
            "storedFields": {"include": stored_fields},
        },
        name=index_name,
        type="search",
    )


def check_search_index_exists(collection: Collection, index_name: str) -> bool:
    """
    Checks if a vector search index exists.

    Args:
        collection: MongoDB collection
        index_name: Name of the index to check

    Returns:
        bool: True if index exists, False otherwise
    """
    try:
        existing_indexes = collection.list_search_indexes()

        for index in existing_indexes:
            if index.get("name") == index_name:
                return True
        return False

    except OperationFailure as e:
        logger.error(f"Failed to list search indexes: {str(e)}")
        return False
    except ServerSelectionTimeoutError as e:
        logger.error(f"Could not connect to MongoDB server: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error while checking index existence: {str(e)}")
        return False

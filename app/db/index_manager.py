# app/db/index_manager.py
"""
Database Index Manager for startup initialization.
Ensures indexes are created once during application startup instead of per-request.
"""

from typing import Any, Dict, Set

from pymongo.collection import Collection
from pymongo.errors import PyMongoError
from pymongo.operations import SearchIndexModel

from app.config import CustomLogger

from .collection_config import COLLECTIONS_INDEX_CONFIG, SEARCH_INDEXED_COLLECTIONS
from .search_index_helpers import check_search_index_exists

logger = CustomLogger(__name__)


class DatabaseIndexManager:
    """
    Manages database index creation during application startup.
    Tracks which collections have been initialized to avoid duplicate work.
    """

    _initialized_collections: Set[str] = set()
    _index_definitions: Dict[str, Dict[str, Any]] = {}
    _search_index_definitions: Dict[str, list[SearchIndexModel]] = {}

    def __init__(
        self,
        _index_definitions: Dict[str, Dict[str, Any]] = None,
        _search_index_definitions: Dict[str, list[SearchIndexModel]] = None,
    ):
        if _index_definitions:
            self._index_definitions.update(_index_definitions)
        if _search_index_definitions:
            self._search_index_definitions.update(_search_index_definitions)

    @classmethod
    def register_collection_indexes(
        cls, collection_name: str, index_definitions: Dict[str, Any]
    ):
        """
        Register index definitions for a collection.

        Args:
            collection_name: Name of the MongoDB collection
            index_definitions: Dict of index specifications
                Example: {
                    "createdAt": {"keys": [("createdAt", 1)], "options": {}},
                    "compound_idx": {"keys": [("field1", 1), ("field2", -1)], "options": {"unique": True}}
                }
        """
        cls._index_definitions[collection_name] = index_definitions
        logger.debug(
            f"Registered {len(index_definitions)} index definitions for collection '{collection_name}'"
        )

    @classmethod
    def setup_all_indexes(cls, database):
        """
        Create all registered indexes during application startup.

        Args:
            database: MongoDB database instance
        """
        logger.info("🏗️  Setting up database indexes...")

        total_indexes = 0

        combined_collection_names = set(cls._index_definitions.keys()).union(
            cls._search_index_definitions.keys()
        )

        for collection_name in combined_collection_names:
            index_defs = cls._index_definitions.get(collection_name, {})
            search_indexes = cls._search_index_definitions.get(collection_name, [])
            try:
                collection = database[collection_name]
                indexes_created = cls._setup_collection_indexes(
                    collection, collection_name, index_defs, search_indexes
                )
                total_indexes += indexes_created
                cls._initialized_collections.add(collection_name)

            except PyMongoError as e:
                logger.error(
                    f"❌ Failed to setup indexes for collection '{collection_name}': {str(e)}"
                )
                raise e

        logger.info(
            f"✅ Successfully created {total_indexes} indexes across {len(cls._index_definitions)} collections"
        )

    @classmethod
    def _setup_collection_indexes(
        cls,
        collection: Collection,
        collection_name: str,
        index_definitions: Dict[str, Any],
        search_indexes: list[SearchIndexModel] = None,
    ) -> int:
        """
        Setup indexes for a specific collection.

        Args:
            collection: MongoDB collection instance
            collection_name: Name of the collection
            index_definitions: Index definitions for this collection

        Returns:
            Number of indexes created
        """
        indexes_created_count = 0

        for index_name, index_spec in index_definitions.items():
            try:
                keys = index_spec.get("keys", [])
                options = index_spec.get("options", {})

                # Add index name to options if not specified
                if "name" not in options:
                    options["name"] = index_name

                collection.create_index(keys, **options)
                indexes_created_count += 1
                logger.debug(
                    f"  ✓ Created index '{index_name}' on collection '{collection_name}'"
                )

            except PyMongoError as e:
                # Log warning but don't fail - index might already exist
                logger.warning(
                    f"  ⚠️  Index '{index_name}' on '{collection_name}': {str(e)}"
                )

        for search_index in search_indexes or []:
            if not isinstance(search_index, SearchIndexModel):
                logger.warning(
                    f"  ⚠️  Invalid search index definition for '{collection_name}': {search_index}"
                )
                continue
            try:
                index_name = search_index.document.get("name")
                if index_name is None:
                    logger.warning(
                        f"  ⚠️  Search index for '{collection_name}' missing name: {search_index}"
                    )
                    continue
                if not check_search_index_exists(collection, index_name):
                    collection.create_search_index(search_index)
                    indexes_created_count += 1
                    logger.debug(
                        f"  ✓ Created search index '{index_name}' on collection '{collection_name}'"
                    )
                else:
                    logger.debug(
                        f"  ℹ️  Search index '{index_name}' already exists on collection '{collection_name}'"
                    )

            except PyMongoError as e:
                logger.warning(
                    f"  ⚠️  Search index '{index_name}' on '{collection_name}': {str(e)}"
                )

        return indexes_created_count

    @classmethod
    def is_collection_initialized(cls, collection_name: str) -> bool:
        """Check if a collection's indexes have been initialized."""
        return collection_name in cls._initialized_collections

    @classmethod
    def reset(cls):
        """Reset the manager state (useful for testing)."""
        cls._initialized_collections.clear()
        cls._index_definitions.clear()


# Global instance
index_manager = DatabaseIndexManager(
    _index_definitions=COLLECTIONS_INDEX_CONFIG,
    _search_index_definitions=SEARCH_INDEXED_COLLECTIONS,
)

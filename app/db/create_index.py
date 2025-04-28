from pymongo.collection import Collection
from pymongo.operations import SearchIndexModel
from pymongo.errors import OperationFailure, ServerSelectionTimeoutError
from app.utils.logging_utils import CustomLogger

# Configure logging
logger = CustomLogger(__name__)


def create_vector_search_index_if_not_exists(collection: Collection,
                                             index_name: str,
                                             similarity: str = "cosine") -> bool:
    """
    Creates a vector search index if it doesn't already exist.

    Args:
        collection: MongoDB collection
        index_name: Name of the index to create
        similarity: Similarity metric to use (default: cosine)

    Returns:
        bool: True if index exists or was created successfully, False otherwise
    """
    try:
        # the normal indexes are always create if not exists
        collection.create_index([("knowledgeDomain", 1), ("type", 1)], unique=False)
        collection.create_index([("fileId", 1)], unique=False)
        if check_vector_search_index_exists(collection, index_name=index_name):
            logger.info(f"Verified for collection '{collection.name}' that search index '{index_name}' exists")
            return True
        else:
            return create_vector_search_index(collection, index_name=index_name, similarity=similarity)
    except Exception as e:
        logger.error(f"Failed to check/create vector search index: {str(e)}")
        return False


def create_vector_search_index(collection: Collection,
                               index_name: str,
                               embedding_dimensions: int = 1536,
                               similarity: str = "cosine") -> bool:
    """
    Creates a vector search index with error handling.

    Args:
        collection: MongoDB collection
        index_name: Name of the index to create
        similarity: Similarity metric to use (default: cosine)

    Returns:
        bool: True if index was created successfully, False otherwise
    """
    try:
        search_index_model = SearchIndexModel(
            definition={
                "fields": [
                    {
                        "type": "vector",
                        "path": "embedding",
                        "numDimensions": embedding_dimensions,
                        "similarity": similarity
                    },
                    {
                        "type": "filter",
                        "path": "knowledgeDomain",
                    },
                    {
                        "type": "filter",
                        "path": "type",
                    }
                ]
            },
            name=index_name,
            type="vectorSearch"
        )

        logger.info(f"Creating search index '{index_name}' in collection '{collection.name}'")
        collection.create_search_index(model=search_index_model)
        logger.info(f"Successfully created search index '{index_name}'")
        return True

    except OperationFailure as e:
        logger.error(f"MongoDB operation failed while creating index '{index_name}': {str(e)}")
        return False
    except ServerSelectionTimeoutError as e:
        logger.error(f"Could not connect to MongoDB server: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error while creating index '{index_name}': {str(e)}")
        return False


def check_vector_search_index_exists(collection: Collection, index_name: str) -> bool:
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

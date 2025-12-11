from app.db.search_index_helpers import (
    search_index_template,
    vector_search_index_template,
)

def search_index_name_for_collection(collection_name: str) -> str:
    """Get the names of search indexes for a given collection."""
    return f"{collection_name}_search_idx"


def vector_search_index_name_for_collection(collection_name: str) -> str:
    """Get the name of the vector search index for a given collection."""
    return f"{collection_name}_vector_idx"

VECTOR_SCORE_FN = "cosine"

YOUR_COLLECTION_NAME = "your_collection_name"
OTHER_COLLECTION_NAME = "other_collection_name"

COLLECTIONS_INDEX_CONFIG = {
    YOUR_COLLECTION_NAME: {
        "created_at_idx": {"keys": [("createdAt", -1)], "options": {"background": True}},
    },
    OTHER_COLLECTION_NAME: {
        "created_at_idx": {"keys": [("createdAt", -1)], "options": {"background": True}},
    },
}

SEARCH_INDEXED_COLLECTIONS = {
    YOUR_COLLECTION_NAME: [
        search_index_template(
            index_name=search_index_name_for_collection(YOUR_COLLECTION_NAME),
            filter_fields_with_type=[
                ("entity_type", "token"),
                ("security_level", "number"),
            ],
        ),
        vector_search_index_template(
            index_name=vector_search_index_name_for_collection(YOUR_COLLECTION_NAME),
            similarity=VECTOR_SCORE_FN,
            filter_fields=["entity_type", "security_level"],
        ),
    ]
}
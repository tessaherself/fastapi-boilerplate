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

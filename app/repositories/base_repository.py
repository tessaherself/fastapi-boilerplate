from datetime import datetime, timezone
from typing import Generic, TypeVar, Optional, List, Type, Tuple, Any, Union
from pydantic import BaseModel, Field
from app.core.object_id import ObjectId
from pymongo.database import Database
from pymongo.collection import Collection
from pymongo.errors import PyMongoError
from app.utils.logging_utils import CustomLogger
from app.utils.query_syntax import BaseQuery
from functools import wraps
import traceback

logger = CustomLogger(__name__)

T = TypeVar("T", bound=BaseModel)


def handle_mongo_errors(func):
    """Decorator to handle MongoDB operation errors"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except PyMongoError as e:
            logger.error(f"MongoDB error in {func.__name__}: {str(e)}")
            logger.debug(f"Stack trace: {traceback.format_exc()}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in {func.__name__}: {str(e)}")
            logger.debug(f"Stack trace: {traceback.format_exc()}")
            raise

    return wrapper


class BaseMongoModel(BaseModel):
    """Base MongoDB model with common fields and functionality"""

    id: Optional[ObjectId] = Field(None, alias="_id")
    created_at: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc), alias="createdAt")
    updated_at: Optional[datetime] = Field(None, alias="updatedAt")

    class Config:
        from_attributes = True
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

    def to_mongo_dict(self) -> dict:
        """Convert model to MongoDB compatible dictionary"""
        dict_data = self.model_dump(by_alias=True)
        if dict_data.get("_id") is None:
            dict_data.pop("_id", None)
        return dict_data


class BaseRepository(Generic[T]):
    """Base repository class for MongoDB operations"""

    def __init__(self, database: Database, collection_name: str, model_class: Type[T]):
        self.collection: Collection = database[collection_name]
        self.model_class = model_class

        # Create indexes if needed
        self._setup_indexes()

    def _setup_indexes(self):
        """Setup any necessary indexes for the collection"""
        try:
            # Example: Create an index on created_at field
            self.collection.create_index("createdAt")
            # Add more indexes as needed
        except PyMongoError as e:
            logger.warning(f"Failed to create indexes: {str(e)}")

    @handle_mongo_errors
    def create(self, model: T) -> T:
        """Create a new document"""
        logger.info(f"Creating new {self.model_class.__name__} document")

        if isinstance(model, BaseMongoModel):
            model.created_at = datetime.now(timezone.utc)
            model.updated_at = model.created_at

        mongo_dict = model.to_mongo_dict() if hasattr(model, "to_mongo_dict") else model.model_dump(by_alias=True)
        if "_id" in mongo_dict and mongo_dict["_id"] is None:
            mongo_dict.pop("_id")

        result = self.collection.insert_one(mongo_dict)
        model.id = result.inserted_id

        logger.debug(f"Created document with ID: {result.inserted_id}")
        return model

    @handle_mongo_errors
    def upsert(self, upsert_model: T, identifier_fields: str | List[str] = "id") -> T:
        # get id of existing model if not found, create a new one
        logger.info(f"Upserting {self.model_class.__name__} document")

        if isinstance(identifier_fields, str):
            identifier_fields = [identifier_fields]

        match_model = upsert_model.model_copy()
        # for attribute not in identifier_fields set to none
        for field in self.model_class.model_fields:
            if field not in identifier_fields:
                match_model.__setattr__(field, None)
        filter_dict = match_model.model_dump(by_alias=True, exclude_unset=True, exclude_none=True)
        if filter_dict:
            existing_model = self.collection.find_one(filter_dict)
            if existing_model:
                logger.info(f"Found existing document with ID: {existing_model.get('_id')}")
                return self.update(existing_model.get("_id"),
                                   upsert_model.model_dump(by_alias=True,
                                                           exclude_unset=True,
                                                           exclude_none=True)
                                   )

        logger.info("No existing document found, creating a new one")
        return self.create(upsert_model)

    @handle_mongo_errors
    def get_by_id(self, id: ObjectId) -> Optional[T]:
        """Get a document by ID"""
        logger.debug(f"Fetching document by ID: {id}")

        if not isinstance(id, ObjectId):
            try:
                object_id = ObjectId(id)
            except Exception as e:
                logger.warning(f"Invalid ObjectId format: {id}", e)
                return None
        else:
            object_id = id

        document = self.collection.find_one({"_id": object_id})
        if document:
            return self.model_class(**document)
        return None

    @handle_mongo_errors
    def get_by_field(self, field: str, value: Any) -> Optional[T]:
        """Get a document by any field"""
        logger.debug(f"Fetching document by field: {field}={value}")

        document = self.collection.find_one({field: value})
        if document:
            return self.model_class(**document)
        return None

    @handle_mongo_errors
    def update(self, id: Union[str, ObjectId], update_dict: dict) -> bool:
        """Update a document"""
        logger.info(f"Updating document {id}")
        logger.debug(f"Update data: {update_dict}")

        if not isinstance(id, ObjectId):
            try:
                object_id = ObjectId(id)
            except Exception as e:
                logger.warning(f"Invalid ObjectId format: {id}", e)
                return None
        else:
            object_id = id

        update_dict.pop("_id", None)
        update_dict["updatedAt"] = datetime.now(timezone.utc)
        result = self.collection.update_one({"_id": object_id}, {"$set": update_dict})

        success = result.modified_count > 0
        if success:
            logger.debug(f"Successfully updated document {id}")
        else:
            logger.warning(f"Document {id} was not updated")
        return success

    @handle_mongo_errors
    def update_by_field(self, field: str, value: Any, update_dict: dict) -> bool:
        """Update a document by any field"""
        logger.info(f"Updating document by field: {field}={value}")
        logger.debug(f"Update data: {update_dict}")

        update_dict["updatedAt"] = datetime.now(timezone.utc)
        result = self.collection.update_one({field: value}, {"$set": update_dict})

        success = result.modified_count > 0
        if success:
            logger.debug(f"Successfully updated document with {field}={value}")
        else:
            logger.warning(f"Document with {field}={value} was not updated")
        return success

    @handle_mongo_errors
    def delete(self, id: str) -> bool:
        """Delete a document"""
        logger.info(f"Deleting document {id}")

        if not isinstance(id, ObjectId):
            try:
                object_id = ObjectId(id)
            except Exception as e:
                logger.warning(f"Invalid ObjectId format: {id}", e)
                return None
        else:
            object_id = id

        result = self.collection.delete_one({"_id": object_id})

        success = result.deleted_count > 0
        if success:
            logger.debug(f"Successfully deleted document {id}")
        else:
            logger.warning(f"Document {id} was not found or not deleted")
        return success

    def query(self, query: BaseQuery):
        """Query documents with pagination"""

        for key, value in query.filter.items():
            # if begins with "objectid(" and ends with ")"
            if isinstance(value, str) and value.lower().startswith("objectid(") and value.endswith(")"):
                query.filter[key] = ObjectId(value[9:-1])

        return self.list(
            filter_dict=query.filter,
            skip=query.skip,
            limit=query.limit,
            sort_field=query.sort_by,
            sort_order=1 if query.sort == "asc" else -1,
        )

    @handle_mongo_errors
    def list(
        self, filter_dict: dict = None, skip: int = 0, limit: int = None, sort_field: str = None, sort_order: int = 1
    ) -> Tuple[List[T], int]:
        """List documents with pagination"""
        logger.info("Listing documents")
        logger.debug(f"Filter: {filter_dict}, Skip: {skip}, Limit: {limit}, Sort: {sort_field}")

        query = filter_dict or {}

        # Get total count
        total = self.collection.count_documents(query)

        # Build cursor
        cursor = self.collection.find(query)
        if sort_field:
            cursor = cursor.sort(sort_field, sort_order)
        cursor = cursor.skip(skip)
        if limit:
            cursor = cursor.limit(limit)

        # Get results and convert to models
        documents = [self.model_class(**doc) for doc in cursor]

        logger.info(f"Found {len(documents)} documents (total: {total})")
        return documents, total

    @handle_mongo_errors
    def bulk_create(self, models: List[T]) -> List[T]:
        """Create multiple documents"""
        logger.info(f"Bulk creating {len(models)} documents")

        current_time = datetime.now(timezone.utc)
        documents = []

        for model in models:
            if isinstance(model, BaseMongoModel):
                model.created_at = current_time
                model.updated_at = current_time

            mongo_dict = model.to_mongo_dict() if hasattr(model, "to_mongo_dict") else model.model_dump(by_alias=True)
            documents.append(mongo_dict)

        result = self.collection.insert_many(documents)

        # Update models with their new IDs
        for model, inserted_id in zip(models, result.inserted_ids):
            model.id = inserted_id

        logger.debug(f"Successfully created {len(models)} documents")
        return models

    @handle_mongo_errors
    def bulk_update(self, updates: List[Tuple[str, dict]]) -> int:
        """Bulk update documents

        Args:
            updates: List of tuples containing (id, update_dict)

        Returns:
            Number of documents updated
        """
        logger.info(f"Bulk updating {len(updates)} documents")

        current_time = datetime.now(timezone.utc)
        operations = []

        for doc_id, update_dict in updates:
            try:
                object_id = ObjectId(doc_id)
                update_dict["updatedAt"] = current_time
                operations.append({"update_one": {"filter": {"_id": object_id}, "update": {"$set": update_dict}}})
            except Exception as e:
                logger.warning(f"Invalid ObjectId format: {doc_id}", e)
                continue

        if not operations:
            return 0

        result = self.collection.bulk_write(operations)
        logger.debug(f"Successfully updated {result.modified_count} documents")
        return result.modified_count

    def remove_duplicates(self, field: str | List[str]) -> int:
        """
            Remove duplicate documents based on one or more fields.
            Accepts a string or a list of strings as the field(s) to check for duplicates.
        """
        if isinstance(field, str):
            logger.info(f"Removing duplicates based on field: {field}")
            group_id = f"${field}"
        elif isinstance(field, list):
            logger.info(f"Removing duplicates based on fields: {field}")
            group_id = {f: f"${f}" for f in field}
        else:
            raise TypeError("field must be a str or list of str")

        pipeline = [
            {
                "$group": {
                    "_id": group_id,
                    "ids": {"$push": "$_id"},
                    "count": {"$sum": 1},
                }
            },
            {
                "$match": {
                    "count": {"$gt": 1}
                }
            }
        ]

        duplicates = list(self.collection.aggregate(pipeline))
        total_removed = 0

        for duplicate in duplicates:
            ids_to_remove = duplicate["ids"][1:]
            result = self.collection.delete_many({"_id": {"$in": ids_to_remove}})
            total_removed += result.deleted_count
            logger.debug(f"Removed {result.deleted_count} duplicates for key: {duplicate['_id']}")

        logger.info(f"Total duplicates removed: {total_removed}")
        return total_removed

from bson import ObjectId as bsonObjectId
from pydantic_core import core_schema
from pydantic import GetCoreSchemaHandler
from typing import Any, Generic, TypeVar, Type, ClassVar

T = TypeVar("T")
P = TypeVar("P")


class classproperty(Generic[T]):
    def __init__(self, func):
        self.func = func

    def __get__(self, instance, owner):
        return self.func(owner)


class ObjectId(bsonObjectId, Generic[P]):
    # nice way to have a two way link between ObjectId and the trait class
    # even if it won't propagate to database we can use it for typing purposes
    # and then directly see what class is expected
    _prop_cls: ClassVar[Type[P]]

    # This init with super ensures that ObjectId has the same capabilities
    # for pymongo as bsonObjectId
    def __init__(self, oid: str | bsonObjectId | bytes | None = None) -> None:
        super().__init__(oid)

    # This helps the openapi schema generator to understand that this will be
    # returned as a string in the response (because of the json_encoders in FastAPI)
    @classmethod
    def __get_pydantic_json_schema__(cls, *args):
        return {"type": "string", "format": "objectid"}

    # This ensures that if we get from mongodb a bsonObjectId,
    # wherever we use it in our code, it will be converted to our custom ObjectId
    @classmethod
    def __get_validators__(cls):
        # Register the validation function for this type
        yield cls.validate

    @classmethod
    def validate(cls, value, *args):
        # If the value is already an ObjectId, return it
        if isinstance(value, bsonObjectId):
            return cls(value)
        # Try to create an ObjectId from the string or bytes
        try:
            return cls(str(value))
        except Exception as e:
            raise ValueError(f"Invalid ObjectId: {value}") from e

    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: Any,
        handler: GetCoreSchemaHandler,
    ) -> core_schema.CoreSchema:
        return core_schema.no_info_plain_validator_function(
            cls.validate,
            serialization=core_schema.plain_serializer_function_ser_schema(
                str,
                when_used="json",
            ),
        )

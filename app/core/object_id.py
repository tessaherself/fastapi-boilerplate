from bson.objectid import ObjectId as bsonObjectId


class ObjectId(bsonObjectId):
    # This init with super ensures that ObjectId has the same capabilities for pymongo as bsonObjectId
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

from pydantic import BaseModel, Field
from app.core.object_id import ObjectId
from datetime import datetime, timezone


class BaseMongoModel(BaseModel):
    id: ObjectId | None = Field(None, alias="_id", description="System identifier")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")


base_mongo_model_config = {
    "from_attributes": True,
    "use_enum_values": True,
    "json_encoders": {
        ObjectId: str,
    },
}

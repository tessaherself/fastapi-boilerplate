from pydantic import Field
from app.core.object_id import ObjectId

from app.db.models.base_mongo_model import BaseMongoModel, base_mongo_model_config


class SiteModel(BaseMongoModel):

    brand_id: ObjectId = Field(
        ...,
        description="Brand identifier",
        example="507f1f77bcf86cd799439011",
    )

    url: str = Field(
        ...,
        description="URL of the site",
        example="https://example.com",
    )

    model: str = Field(
        ...,
        description="Model name",
        example="embedding_model_v3",
    )

    vector: list[float] = Field(
        ...,
        description="Embedded Vector representation of the site",
        example=[0.1, 0.2, 0.3],
    )
    content: str = Field(
        ...,
        description="Content of the site",
        example="This is an example site content.",
    )

    model_config = base_mongo_model_config

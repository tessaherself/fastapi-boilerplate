from uuid import uuid4

from pydantic import Field
from app.db.models.base_mongo_model import BaseMongoModel, base_mongo_model_config


class BrandModel(BaseMongoModel):
    """
    Brand Model representing a brand in the system.

    Attributes:
        name (str): Name of the brand.
        description (str): Description of the brand.
    """

    name: str = Field(
        ...,
        description="Name of the brand",
        example="Example Brand",
    )
    description: str = Field(
        ...,
        description="Description of the brand",
        example="This is an example brand.",
    )

    api_key: str = Field(
        default_factory=lambda: str(uuid4()),
        description="API key for the brand",
        example="1234567890abcdef",
    )

    model_config = base_mongo_model_config

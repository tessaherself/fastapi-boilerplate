from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.repositories.base_repository import BaseRepository
from app.db.connect import MongoDBConnection, BRAND_COLLECTION
from app.db.models.brand_model import BrandModel

from app.utils.query_syntax import BaseQuery, common_query_params


from app.core.auth import get_current_user

db = MongoDBConnection().get_database()
brand_repository = BaseRepository(db, BRAND_COLLECTION, BrandModel)

# Create a FastAPI router instance
router = APIRouter()


# Create a Brand

class CreateBrandRequest(BaseModel):
    """
    Request model for creating a new brand.
    This model is used to validate the input data for creating a brand.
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


router = APIRouter()


@router.post("/create", response_model=BrandModel)
async def create_brand(
    brand_req: CreateBrandRequest,
    _=Depends(get_current_user)
) -> BrandModel:
    """
    Create a new brand in the database.
    This endpoint accepts a JSON payload with the brand details and returns the created brand.

    - **name**: Name of the brand
    - **description**: Description of the brand

    """
    brand_model = BrandModel(**brand_req.model_dump())

    # Save the brand to the database
    created_brand = brand_repository.create(brand_model)
    return created_brand


class BrandListResponse(BaseModel):

    total: int = Field(
        ...,
        description="Total number of brands",
        example=100,
    )
    items: list[BrandModel] = Field(
        ...,
        description="List of brands",
        example=[
            {
                "id": "507f1f77bcf86cd799439011",
                "name": "Example Brand",
                "description": "This is an example brand.",
            }
        ],
    )


@router.get("/list", response_model=BrandListResponse)
async def get_brands(
    _=Depends(get_current_user),
    query: BaseQuery = Depends(common_query_params)
) -> BrandListResponse:
    """
    Get a list of brands from the database.
    This endpoint accepts query parameters for pagination and filtering.

    - **page**: Page number for pagination
    - **limit**: Number of items per page
    - **sort_by**: Field to sort by
    - **sort_order**: Sort order (asc or desc)
    """

    # Fetch the brands from the database
    brands, total = brand_repository.query(query)

    # Create the response model
    response = BrandListResponse(
        total=total,
        items=brands,
    )

    return response

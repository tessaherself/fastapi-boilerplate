from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from typing import Union

from app.repositories.base_repository import BaseRepository
from app.db.connect import MongoDBConnection, SITE_COLLECTION
from app.db.models.site_model import SiteModel
from app.utils.query_syntax import BaseQuery, common_query_params

from app.core.object_id import ObjectId
from app.core.auth import get_current_user
from app.core.api_key_auth import validate_api_key

db = MongoDBConnection().get_database()
site_repository = BaseRepository(db, SITE_COLLECTION, SiteModel)
# Create a FastAPI router instance
router = APIRouter()


# Create a Site

class CreateSiteRequest(BaseModel):
    """
    Request model for creating a new site.
    This model is used to validate the input data for creating a site.
    """

    brand_id: Union[str, ObjectId] = Field(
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


@router.post("/create", response_model=SiteModel)
async def create_site(
    site_req: CreateSiteRequest,
    api_key: str = Query(..., alias="api-key"),
) -> SiteModel:
    """
    Create a new site in the database.
    This endpoint accepts a JSON payload with the site details and returns the created site.

    - **brand**: Brand identifier
    - **url**: URL of the site
    - **vector**: Embedded Vector representation of the site
    - **content**: Content of the site

    """
    site_req.brand_id = ObjectId(site_req.brand_id)

    assert validate_api_key(api_key, site_req.brand_id), "Invalid API key"

    site_model = SiteModel(**site_req.model_dump())

    # Save the site to the database
    created_site = site_repository.create(site_model)
    return created_site


class SiteListResponse(BaseModel):
    """
    Response model for listing sites.
    This model is used to return a list of sites along with pagination information.
    """
    total: int = Field(
        ...,
        description="Total number of sites",
        example=100,
    )
    sites: list[SiteModel] = Field(
        ...,
        description="List of sites",
    )


@router.get("/list", response_model=SiteListResponse)
async def list_sites(
    _=Depends(get_current_user),
    query: BaseQuery = Depends(common_query_params),
) -> SiteListResponse:
    """
    List all sites in the database.
    This endpoint returns a paginated list of sites.

    - **page**: Page number for pagination
    - **limit**: Number of items per page
    """
    # Fetch the sites from the database
    sites = site_repository.list(query)

    total = len(sites)

    return SiteListResponse(total=total, sites=sites)

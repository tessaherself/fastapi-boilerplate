from fastapi import APIRouter, Request, Query, Depends, HTTPException
from typing import Optional
from app.core.object_id import ObjectId
from app.utils.logging_utils import CustomLogger
from app.core.auth import get_current_user
from app.core.api_key_auth import validate_api_key
from app.services.retrieve_service import RetrieveService, SynergySearchResult
from app.repositories.base_repository import BaseRepository
from app.db.models.site_model import SiteModel
from app.db.connect import MongoDBConnection, SITE_COLLECTION

router = APIRouter()


logger = CustomLogger(__name__)


@router.get("/site", response_model=list[SynergySearchResult])
def search_site(
    request: Request,
    url: str = Query(..., description="URL of the site to search for."),
    api_key: Optional[str] = Query(None, alias="api-key",
                                   description="Optional: API key for authentication if you are not signed in."),
    retrieve_service: RetrieveService = Depends(RetrieveService)
):
    """
    Search for sites based on a query.
    """
    logger.info(f"Searching for sites that are similar to {url}")

    db = MongoDBConnection().get_database()
    site_repo = BaseRepository(db, SITE_COLLECTION, SiteModel)

    logger.info(f"Searching for site with URL: {url}")

    site_obj = site_repo.get_by_field("url", url)
    if not site_obj:
        return HTTPException(status_code=404, detail="Site not found in our database.")

    # Validate API key
    try:
        validate_api_key(api_key, brand_id=site_obj.brand_id)
    except Exception:
        get_current_user(request=request)

    # Retrieve results
    results = retrieve_service.retrieve(site_obj.vector, brand_id=site_obj.brand_id, first_n_elements=20)

    return results


@router.get("/text", response_model=list[SynergySearchResult])
def search_text(
    request: Request,
    text: str = Query(..., description="Site content for which we search"),
    brand_id: str = Query(..., description="Brand id of the sites"),
    api_key: Optional[str] = Query(None, alias="api-key",
                                   description="Optional: API key for authentication if you are not signed in."),
    retrieve_service: RetrieveService = Depends(RetrieveService)
):
    """
    Search for sites based on a text query.
    """
    logger.info(f"Received search request with query: {text}")

    brand_id = ObjectId(brand_id)

    # Validate API key
    try:
        validate_api_key(api_key, brand_id=brand_id)
    except Exception:
        get_current_user(request=request)

    # Embed the query
    query_vector = retrieve_service.embed_query(text)

    # Retrieve results
    results = retrieve_service.retrieve(query_vector, brand_id=brand_id, first_n_elements=20)

    return results

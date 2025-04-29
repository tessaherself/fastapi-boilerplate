
from typing import Optional
from fastapi import Request, HTTPException
from app.core.object_id import ObjectId

from app.utils.logging_utils import CustomLogger

from app.repositories.base_repository import BaseRepository
from app.db.models.brand_model import BrandModel
from app.db.connect import MongoDBConnection, BRAND_COLLECTION

brand_repo = BaseRepository(MongoDBConnection().get_database(), BRAND_COLLECTION, BrandModel)

logger = CustomLogger(__name__)


def validate_api_key(api_key: str, brand_id: ObjectId) -> bool:
    """Validate JWT token from Zitadel"""

    brand = brand_repo.get_by_id(brand_id)

    if not brand:
        logger.info(f"Brand with ID {brand_id} not found")
        raise HTTPException(status_code=404, detail="Brand not found")

    if brand.api_key != api_key:
        logger.info(f"Invalid API key for brand ID {brand_id}")
        raise HTTPException(status_code=401, detail="Invalid API key")

    logger.info(f"API key validated successfully for brand ID {brand_id}")
    return True


def extract_api_key_from_request(request: Request) -> Optional[str]:
    """Extract JWT token from Authorization header"""
    auth_header = request.headers.get("x-api-key")
    return auth_header

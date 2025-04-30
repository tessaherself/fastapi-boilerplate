import openai
from pydantic import BaseModel, Field
from app.utils.logging_utils import CustomLogger
from app.core.settings import settings
from app.db.connect import (
    MongoDBConnection,
    SITE_COLLECTION,
    VECTOR_INDEX_NAME,
)


# Configure logger
logger = CustomLogger(__name__)


class SynergySearchResult(BaseModel):
    url: str = Field(
        ...,
        description="URL of the site",
        example="https://example.com",
    )
    similarity: float = Field(
        ...,
        description="Similarity score",
        example=0.95,
    )


class RetrieveService:
    def __init__(self):

        self.collection = MongoDBConnection().get_database()[SITE_COLLECTION]

        self.client = openai.Client(api_key=settings.OPENAI_API_KEY)

    def embed_query(self, query: str) -> list[float]:
        response = self.client.embeddings.create(
            model="text-embedding-3-small",
            input=query,
        )
        vector = response.data[0].embedding
        assert len(vector) == settings.EMBEDDING_DIMENSIONS
        return vector

    def retrieve(self,
                 query_vector: list[float],
                 brand_id: str,
                 first_n_elements: int = None) -> list[SynergySearchResult]:

        if first_n_elements is None:
            first_n_elements = 10

        vector_search_stage_base = {
            "index": VECTOR_INDEX_NAME,
            "path": "vector",
            "queryVector": query_vector,
            "numCandidates": 150,
            "limit": first_n_elements,
            "exact": False,
            "filter": {
                "brand_id": brand_id,
            },
        }

        populate_stages = [
            {"$addFields": {"score": {"$meta": "vectorSearchScore"}}},
        ]

        project_fields = [
            "url",
            "score",
        ]

        search_query = [{"$vectorSearch": vector_search_stage_base}] + populate_stages

        search_query += [
            {"$project": {field: 1 for field in project_fields}},
            {"$sort": {"score": -1}},
        ]

        aggregate_options = {
            "allowDiskUse": True,
            "maxTimeMS": 60000,
        }

        results = self.collection.aggregate(search_query, **aggregate_options)
        return [
            SynergySearchResult(
                url=result["url"],
                similarity=result["score"],
            )
            for result in results
        ]

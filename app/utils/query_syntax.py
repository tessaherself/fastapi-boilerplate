from typing import Any
from pydantic import BaseModel
from fastapi import Query
from typing import Optional
from pydantic import Field, field_validator


class BaseQuery(BaseModel):
    filter: dict[str, Any] = Field({}, description="Fields to filter on")
    skip: int = 0
    limit: int = 50
    sort_by: Optional[str] = None
    sort: str = Field("asc", description="Sort order (asc or desc)")

    @field_validator("sort")
    def validate_sort(cls, value: str) -> str:
        if value not in {"asc", "desc"}:
            raise ValueError("sort must be either 'asc' or 'desc'")
        return value


def common_query_params(
    filter_by: list[str] = Query(
        [],
        description="Fields to filter e.g. filterBy=status&filterBy=date",
        examples=["status", "date"],  # Example is shown here for Swagger UI
        alias="filterBy"
    ),
    filter_value: list[str] = Query(
        [],
        description="Values for each filter field e.g. filterValue=active&filterValue=2024-01-01",
        examples=["active", "2024-01-01"],  # Example here, matching the query format
        alias="filterValue"
    ),    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(50, ge=1, le=100, description="Number of records to return"),
    sort_by: Optional[str] = Query(
        None,
        description="Sort results by field",
        alias="sortBy"),
    sort: str = Query("asc", description="Sort order (asc or desc)", pattern="^(asc|desc)$"),
) -> BaseQuery:
    return BaseQuery(
        filter=dict(zip(filter_by, filter_value)),
        skip=skip,
        limit=limit,
        sort_by=sort_by,
        sort=sort
    )


class BaseQueryResponse(BaseModel):
    total: int
    limit: int
    skip: int
    items: list[Any]

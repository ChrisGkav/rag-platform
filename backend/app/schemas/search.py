import uuid
from typing import Literal

from pydantic import BaseModel, Field

SearchMode = Literal["vector", "keyword", "hybrid"]


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)
    mode: SearchMode = "hybrid"


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    page: int | None
    content: str
    score: float
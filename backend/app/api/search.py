from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.db.session import get_session
from app.ingestion.embeddings import EmbeddingError
from app.retrieval.search import search_chunks
from app.schemas.search import SearchHit, SearchRequest

router = APIRouter(prefix="/search", tags=["search"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


@router.post("", response_model=list[SearchHit])
async def search(
    body: SearchRequest, current_user: CurrentUser, session: SessionDep
) -> list[SearchHit]:
    try:
        return await search_chunks(
            session, current_user.id, body.query, body.limit, body.mode
        )
    except EmbeddingError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Embedding service unavailable"
        )
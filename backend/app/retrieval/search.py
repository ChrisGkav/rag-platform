import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.embeddings import embed_query
from app.models import Chunk, Document
from app.schemas.search import SearchHit


async def vector_search(
    session: AsyncSession, owner_id: uuid.UUID, query: str, limit: int
) -> list[SearchHit]:
    query_vector = await embed_query(query)
    distance = Chunk.embedding.cosine_distance(query_vector)
    statement = (
        select(Chunk, Document.filename, distance.label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.owner_id == owner_id)
        .order_by(distance)
        .limit(limit)
    )
    result = await session.execute(statement)
    return [
        SearchHit(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            filename=filename,
            chunk_index=chunk.chunk_index,
            page=chunk.page,
            content=chunk.content,
            score=1.0 - dist,
        )
        for chunk, filename, dist in result.all()
    ]
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.embeddings import embed_query
from app.models import Chunk, Document
from app.schemas.search import SearchHit, SearchMode

CANDIDATES = 50
RRF_K = 60

Row = tuple[Chunk, str, float]


def _to_hit(chunk: Chunk, filename: str, score: float) -> SearchHit:
    return SearchHit(
        chunk_id=chunk.id,
        document_id=chunk.document_id,
        filename=filename,
        chunk_index=chunk.chunk_index,
        page=chunk.page,
        content=chunk.content,
        score=score,
    )


async def _vector_rows(
    session: AsyncSession, owner_id: uuid.UUID, query_vector: list[float], limit: int
) -> list[Row]:
    distance = Chunk.embedding.cosine_distance(query_vector)
    statement = (
        select(Chunk, Document.filename, distance.label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.owner_id == owner_id)
        .order_by(distance)
        .limit(limit)
    )
    result = await session.execute(statement)
    return [(chunk, filename, 1.0 - dist) for chunk, filename, dist in result.all()]


async def _keyword_rows(
    session: AsyncSession, owner_id: uuid.UUID, query: str, limit: int
) -> list[Row]:
    ts_query = func.websearch_to_tsquery("english", query)
    rank = func.ts_rank_cd(Chunk.content_tsv, ts_query)
    statement = (
        select(Chunk, Document.filename, rank.label("rank"))
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.owner_id == owner_id, Chunk.content_tsv.op("@@")(ts_query))
        .order_by(rank.desc())
        .limit(limit)
    )
    result = await session.execute(statement)
    return [(chunk, filename, float(score)) for chunk, filename, score in result.all()]


def _fuse(ranked_lists: list[list[Row]], limit: int) -> list[SearchHit]:
    scores: dict[uuid.UUID, float] = {}
    items: dict[uuid.UUID, tuple[Chunk, str]] = {}
    for rows in ranked_lists:
        for position, (chunk, filename, _) in enumerate(rows, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (RRF_K + position)
            items[chunk.id] = (chunk, filename)
    best = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)[:limit]
    return [_to_hit(*items[chunk_id], scores[chunk_id]) for chunk_id in best]


async def search_chunks(
    session: AsyncSession,
    owner_id: uuid.UUID,
    query: str,
    limit: int,
    mode: SearchMode,
) -> list[SearchHit]:
    if mode == "keyword":
        rows = await _keyword_rows(session, owner_id, query, limit)
        return [_to_hit(*row) for row in rows]

    query_vector = await embed_query(query)
    if mode == "vector":
        rows = await _vector_rows(session, owner_id, query_vector, limit)
        return [_to_hit(*row) for row in rows]

    vector_rows = await _vector_rows(session, owner_id, query_vector, CANDIDATES)
    keyword_rows = await _keyword_rows(session, owner_id, query, CANDIDATES)
    return _fuse([vector_rows, keyword_rows], limit)
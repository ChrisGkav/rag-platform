import asyncio
import uuid
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.chunker import chunk_segments
from app.ingestion.embeddings import embed_documents
from app.ingestion.extract import ExtractionError, extract_segments
from app.models import Chunk, Document
from app.services.storage import absolute_path


async def mark_failed(session: AsyncSession, document_id: uuid.UUID, message: str) -> None:
    await session.rollback()
    document = await session.get(Document, document_id)
    if document is None:
        return
    document.status = "failed"
    document.error = message[:500]
    await session.commit()


async def process_document(session: AsyncSession, document_id: uuid.UUID) -> None:
    document = await session.get(Document, document_id)
    if document is None:
        return

    document.status = "processing"
    document.error = None
    await session.commit()

    path = absolute_path(document.storage_path)
    extension = Path(document.filename).suffix.lower()

    try:
        segments = await asyncio.to_thread(extract_segments, path, extension)
    except ExtractionError as exc:
        await mark_failed(session, document_id, str(exc))
        return

    chunks = chunk_segments(segments)
    if not chunks:
        await mark_failed(session, document_id, "No text found in document")
        return

    texts = [chunk.text.replace("\x00", "") for chunk in chunks]
    vectors = await embed_documents(texts)

    await session.execute(delete(Chunk).where(Chunk.document_id == document_id))
    session.add_all(
        Chunk(
            document_id=document_id,
            owner_id=document.owner_id,
            chunk_index=chunk.index,
            content=text,
            page=chunk.page,
            embedding=vector,
        )
        for chunk, text, vector in zip(chunks, texts, vectors, strict=True)
    )
    document.status = "ready"
    await session.commit()
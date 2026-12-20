import logging
import uuid
from typing import Any, ClassVar

from arq import Retry
from arq.connections import RedisSettings

from app.core.config import settings
from app.db.session import async_session, engine
from app.ingestion.embeddings import EmbeddingError
from app.ingestion.pipeline import mark_failed, process_document

logger = logging.getLogger(__name__)

MAX_TRIES = 3


async def process_document_job(ctx: dict[str, Any], document_id: str) -> None:
    doc_id = uuid.UUID(document_id)
    async with async_session() as session:
        try:
            await process_document(session, doc_id)
        except EmbeddingError as exc:
            if ctx["job_try"] >= MAX_TRIES:
                await mark_failed(session, doc_id, "Embedding service unavailable")
                return
            raise Retry(defer=ctx["job_try"] * 15) from exc
        except Exception:
            logger.exception("Unexpected error processing document %s", document_id)
            await mark_failed(session, doc_id, "Unexpected error while processing document")


async def shutdown(ctx: dict[str, Any]) -> None:
    await engine.dispose()


class WorkerSettings:
    functions: ClassVar[list[Any]] = [process_document_job]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_tries = MAX_TRIES
    job_timeout = 900
    on_shutdown = shutdown
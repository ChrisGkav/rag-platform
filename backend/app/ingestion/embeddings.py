import httpx

from app.core.config import EMBEDDING_DIMENSIONS, settings

BATCH_SIZE = 32
REQUEST_TIMEOUT = 120.0
DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


class EmbeddingError(Exception):
    pass


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=REQUEST_TIMEOUT)


async def _embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    url = f"{settings.ollama_base_url.rstrip('/')}/api/embed"
    vectors: list[list[float]] = []
    async with _client() as client:
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            payload = {"model": settings.embedding_model, "input": batch}
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()["embeddings"]
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                raise EmbeddingError(f"Embedding request failed: {exc}") from exc
            if len(data) != len(batch) or any(
                len(vector) != EMBEDDING_DIMENSIONS for vector in data
            ):
                raise EmbeddingError("Unexpected embedding response shape")
            vectors.extend(data)
    return vectors


async def embed_documents(texts: list[str]) -> list[list[float]]:
    return await _embed([DOCUMENT_PREFIX + text for text in texts])


async def embed_query(text: str) -> list[float]:
    return (await _embed([QUERY_PREFIX + text]))[0]
import json

import httpx
import pytest

from app.core.config import EMBEDDING_DIMENSIONS
from app.ingestion import embeddings


def _use_handler(monkeypatch, handler):
    def factory() -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(handler))

    monkeypatch.setattr(embeddings, "_client", factory)


def _vectors(count: int, size: int = EMBEDDING_DIMENSIONS) -> list[list[float]]:
    return [[0.0] * size for _ in range(count)]


@pytest.mark.asyncio
async def test_documents_are_prefixed_and_batched(monkeypatch):
    batches = []

    def handler(request: httpx.Request) -> httpx.Response:
        inputs = json.loads(request.content)["input"]
        batches.append(inputs)
        return httpx.Response(200, json={"embeddings": _vectors(len(inputs))})

    _use_handler(monkeypatch, handler)
    result = await embeddings.embed_documents([f"text {i}" for i in range(40)])

    assert len(result) == 40
    assert [len(batch) for batch in batches] == [32, 8]
    assert batches[0][0] == "search_document: text 0"


@pytest.mark.asyncio
async def test_query_is_prefixed(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.extend(json.loads(request.content)["input"])
        return httpx.Response(200, json={"embeddings": _vectors(1)})

    _use_handler(monkeypatch, handler)
    vector = await embeddings.embed_query("what is rag?")

    assert seen == ["search_query: what is rag?"]
    assert len(vector) == EMBEDDING_DIMENSIONS


@pytest.mark.asyncio
async def test_wrong_dimension_raises(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embeddings": _vectors(1, size=10)})

    _use_handler(monkeypatch, handler)
    with pytest.raises(embeddings.EmbeddingError):
        await embeddings.embed_documents(["hello"])


@pytest.mark.asyncio
async def test_server_error_raises(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    _use_handler(monkeypatch, handler)
    with pytest.raises(embeddings.EmbeddingError):
        await embeddings.embed_documents(["hello"])


@pytest.mark.asyncio
async def test_empty_input_makes_no_request(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    _use_handler(monkeypatch, handler)
    assert await embeddings.embed_documents([]) == []
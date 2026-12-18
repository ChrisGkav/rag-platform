from dataclasses import dataclass

from app.ingestion.extract import Segment

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
SENTENCE_ENDS = (". ", "? ", "! ")


@dataclass
class Chunk:
    index: int
    text: str
    page: int | None


def _split_text(text: str, size: int, overlap: int) -> list[str]:
    text = " ".join(text.split())
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window_start = start + int(size * 0.8)
            cut = max(text.rfind(mark, window_start, end) for mark in SENTENCE_ENDS)
            if cut != -1:
                end = cut + 1
            else:
                space = text.rfind(" ", window_start, end)
                if space != -1:
                    end = space
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= len(text):
            break
        next_start = max(end - overlap, start + 1)
        space = text.find(" ", next_start, end)
        start = space + 1 if space != -1 else next_start
    return pieces


def chunk_segments(segments: list[Segment]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for segment in segments:
        for piece in _split_text(segment.text, CHUNK_SIZE, CHUNK_OVERLAP):
            chunks.append(Chunk(index=len(chunks), text=piece, page=segment.page))
    return chunks
from app.ingestion.chunker import CHUNK_SIZE, chunk_segments
from app.ingestion.extract import Segment


def test_empty_input_gives_no_chunks():
    assert chunk_segments([]) == []


def test_short_text_is_one_chunk():
    chunks = chunk_segments([Segment(text="Hello world.", page=1)])
    assert len(chunks) == 1
    assert chunks[0].text == "Hello world."
    assert chunks[0].page == 1
    assert chunks[0].index == 0


def test_long_text_is_split_with_overlap():
    text = " ".join(f"word{i}." for i in range(1000))
    chunks = chunk_segments([Segment(text=text)])
    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))
    first_word_of_second = chunks[1].text.split()[0]
    assert first_word_of_second in chunks[0].text.split()


def test_pages_are_preserved():
    chunks = chunk_segments(
        [Segment(text="First page.", page=1), Segment(text="Second page.", page=2)]
    )
    assert [chunk.page for chunk in chunks] == [1, 2]
    assert [chunk.index for chunk in chunks] == [0, 1]
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ingestion.chunking import chunk_document
from src.ingestion.loaders import RawDocument


def make_doc(word_count: int) -> RawDocument:
    text = " ".join(f"word{i}" for i in range(word_count))
    return RawDocument(doc_id="d1", source_path="d1.md", title="D1", text=text)


def test_short_document_produces_one_chunk():
    doc = make_doc(50)
    chunks = chunk_document(doc, chunk_size_tokens=220, overlap_tokens=40)
    assert len(chunks) == 1
    assert chunks[0].chunk_id == "d1::chunk-0"


def test_long_document_produces_overlapping_chunks():
    doc = make_doc(500)
    chunks = chunk_document(doc, chunk_size_tokens=220, overlap_tokens=40)
    assert len(chunks) > 1
    # consecutive chunks share overlapping words
    first_words = set(chunks[0].text.split())
    second_words = set(chunks[1].text.split())
    assert first_words & second_words


def test_rejects_overlap_larger_than_chunk_size():
    doc = make_doc(100)
    try:
        chunk_document(doc, chunk_size_tokens=50, overlap_tokens=50)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_chunks_carry_classification_through():
    doc = make_doc(50)
    doc.classification = "restricted"
    chunks = chunk_document(doc)
    assert all(c.classification == "restricted" for c in chunks)

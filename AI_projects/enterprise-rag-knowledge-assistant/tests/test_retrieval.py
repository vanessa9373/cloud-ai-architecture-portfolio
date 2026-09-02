import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.access_control.rbac import Role
from src.embeddings.embedder import LocalHashEmbedder
from src.ingestion.chunking import chunk_document
from src.ingestion.loaders import RawDocument
from src.retrieval.retriever import Retriever
from src.retrieval.vector_store import VectorStore


def build_store():
    embedder = LocalHashEmbedder()
    store = VectorStore()
    docs = [
        RawDocument("d1", "d1.md", "PTO Policy", "Employees accrue paid time off monthly.", classification="internal"),
        RawDocument("d2", "d2.md", "Comp Bands", "Executive compensation bands are confidential salary ranges.", classification="restricted"),
    ]
    for doc in docs:
        for chunk in chunk_document(doc, chunk_size_tokens=50, overlap_tokens=5):
            store.add(chunk, embedder.embed(chunk.text))
    return store, embedder


def test_retrieval_respects_rbac_filter():
    store, embedder = build_store()
    retriever = Retriever(store, embedder, top_k=5, min_similarity=0.0)
    results, _ = retriever.retrieve("compensation bands", Role.EMPLOYEE)
    assert all(r.chunk.classification != "restricted" for r in results)


def test_admin_can_retrieve_restricted():
    store, embedder = build_store()
    retriever = Retriever(store, embedder, top_k=5, min_similarity=0.0)
    results, _ = retriever.retrieve("compensation bands", Role.ADMIN)
    assert any(r.chunk.classification == "restricted" for r in results)


def test_vector_store_persists_round_trip(tmp_path):
    store, _embedder = build_store()
    path = str(tmp_path / "store.json")
    store.save(path)
    reloaded = VectorStore()
    reloaded.load(path)
    assert len(reloaded) == len(store)

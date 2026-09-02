"""Document loaders for the ingestion pipeline.

Supports plain text / markdown out of the box (zero dependencies). PDF and
HTML loaders are included behind optional imports so the demo works without
installing anything, but a real deployment can enable them.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class RawDocument:
    doc_id: str
    source_path: str
    title: str
    text: str
    classification: str = "internal"  # public | internal | confidential | restricted
    metadata: dict[str, Any] = field(default_factory=dict)
    loaded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown"}


def _infer_classification(text: str) -> str:
    """Very small heuristic classifier used when a doc has no front-matter.

    Real deployments should require explicit classification metadata; this
    exists so the demo corpus is still access-controlled out of the box.
    """
    lowered = text.lower()
    if "classification: restricted" in lowered:
        return "restricted"
    if "classification: confidential" in lowered:
        return "confidential"
    if "classification: public" in lowered:
        return "public"
    return "internal"


def _parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Parses a minimal `key: value` front-matter block delimited by '---'."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    block = text[3:end].strip()
    body = text[end + 4 :].lstrip("\n")
    meta: dict[str, str] = {}
    for line in block.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip().lower()] = value.strip()
    return meta, body


def load_document(path: str) -> RawDocument:
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document type '{ext}' for {path}")

    with open(path, encoding="utf-8") as fh:
        raw = fh.read()

    meta, body = _parse_front_matter(raw)
    classification = meta.get("classification", _infer_classification(raw))
    title = meta.get("title") or os.path.splitext(os.path.basename(path))[0].replace("_", " ").title()

    doc_id = os.path.relpath(path).replace(os.sep, "/")
    return RawDocument(
        doc_id=doc_id,
        source_path=path,
        title=title,
        text=body.strip(),
        classification=classification,
        metadata={k: v for k, v in meta.items() if k not in {"title", "classification"}},
    )


def load_directory(directory: str) -> list[RawDocument]:
    docs: list[RawDocument] = []
    for root, _dirs, files in os.walk(directory):
        for name in sorted(files):
            ext = os.path.splitext(name)[1].lower()
            if ext in SUPPORTED_EXTENSIONS:
                docs.append(load_document(os.path.join(root, name)))
    return docs

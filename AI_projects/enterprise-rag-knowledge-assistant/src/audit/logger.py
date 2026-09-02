"""Append-only structured audit logging.

Every query, retrieval, generation, and approval decision is written as one
JSON line so the trail can be replayed, exported to a SIEM, or queried with
any JSONL-aware tool. Never mutated or deleted in place — corrections are
new entries referencing the original `event_id`.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class AuditEvent:
    event_id: str
    event_type: str
    actor: str
    role: str
    timestamp: float
    details: dict[str, Any] = field(default_factory=dict)


class AuditLogger:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    def log(self, event_type: str, actor: str, role: str, **details: Any) -> AuditEvent:
        event = AuditEvent(
            event_id=uuid.uuid4().hex,
            event_type=event_type,
            actor=actor,
            role=role,
            timestamp=time.time(),
            details=details,
        )
        with self._lock, open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(event), default=str) + "\n")
        return event

    def read_all(self) -> list[dict[str, Any]]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

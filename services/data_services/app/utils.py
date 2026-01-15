from __future__ import annotations

import base64
from datetime import datetime
from typing import Optional, Tuple
from uuid import UUID


def encode_cursor(ts: datetime, uid: UUID) -> str:
    raw = f"{ts.isoformat()}|{uid}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("utf-8")


def decode_cursor(cursor: Optional[str]) -> Optional[Tuple[datetime, UUID]]:
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("utf-8")).decode("utf-8")
        ts_str, uid_str = raw.split("|", 1)
        ts = datetime.fromisoformat(ts_str)
        return ts, UUID(uid_str)
    except Exception:
        return None

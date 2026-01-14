from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Dict

import psycopg


def conn_params() -> Dict[str, object]:
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "ibkr_agent"),
        "user": os.getenv("POSTGRES_USER", "root"),
        "password": os.getenv("POSTGRES_PASSWORD", "root"),
    }


@contextmanager
def get_connection():
    conn = psycopg.connect(**conn_params())
    try:
        yield conn
    finally:
        conn.close()

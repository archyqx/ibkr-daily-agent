from __future__ import annotations

from pathlib import Path

from libs.db.connection import get_connection

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "infra" / "migrations"


def apply_migrations(migrations_dir: Path = DEFAULT_MIGRATIONS_DIR) -> None:
    migration_files = sorted(p for p in migrations_dir.glob("*.sql"), key=lambda p: p.name)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    file_name TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            conn.commit()

        for path in migration_files:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1 FROM schema_migrations WHERE file_name = %s", (path.name,))
                    if cur.fetchone():
                        print(f"skip {path.name}")
                        continue
                    sql_text = path.read_text(encoding="utf-8")
                    try:
                        cur.execute(sql_text)
                        cur.execute(
                            "INSERT INTO schema_migrations (file_name) VALUES (%s)",
                            (path.name,),
                        )
                        print(f"applied {path.name}")
                    except Exception as exc:
                        conn.rollback()
                        raise RuntimeError(f"Failed applying migration {path.name}: {exc}") from exc


if __name__ == "__main__":
    apply_migrations()

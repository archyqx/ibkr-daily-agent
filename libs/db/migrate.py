from __future__ import annotations

from pathlib import Path

from libs.db.connection import get_connection

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "infra" / "migrations"


def apply_migrations(migrations_dir: Path = DEFAULT_MIGRATIONS_DIR) -> None:
    migration_files = sorted(p for p in migrations_dir.glob("*.sql"), key=lambda p: p.name)
    with get_connection() as conn:
        with conn.cursor() as cur:
            for path in migration_files:
                sql_text = path.read_text(encoding="utf-8")
                cur.execute(sql_text)
            conn.commit()


if __name__ == "__main__":
    apply_migrations()
    print("Migrations applied.")

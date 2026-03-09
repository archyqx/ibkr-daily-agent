from __future__ import annotations

from libs.db.migrate import apply_migrations
from libs.settings import get_settings


def main() -> None:
    settings = get_settings()
    print(f"Applying migrations using DB {settings.postgres_db} at {settings.postgres_host}:{settings.postgres_port}")
    apply_migrations()


if __name__ == "__main__":
    main()

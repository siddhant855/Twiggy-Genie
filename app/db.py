import os
from contextlib import contextmanager

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.catalogue import ROOT

load_dotenv(ROOT / ".env")


def setting(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Set {name} in the project .env or server environment.")
    return value


def values(name: str, default: str = "") -> list[str]:
    return [v.strip().rstrip("/") for v in os.getenv(name, default).split(",") if v.strip()]


def new_pool():
    return ConnectionPool(
        setting("DATABASE_URL"), min_size=0, max_size=6, timeout=12, open=False,
        kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 10},
    )


_pool = None


def start_pool():
    global _pool
    _pool = new_pool()
    _pool.open()


def stop_pool():
    if _pool:
        _pool.close()


@contextmanager
def transaction():
    if _pool is None:
        raise RuntimeError("Database pool is not open")
    with _pool.connection() as db:
        with db.transaction():
            db.execute("SET LOCAL search_path TO pg_catalog, twiggy")
            db.execute("SET LOCAL statement_timeout = '15s'")
            yield db

"""Create the private application schema and refresh only the two catalogue tables."""

import psycopg
from psycopg import sql

from app.catalogue import ROOT, load_catalogue
from app.db import setting


def upsert(cur, table, models):
    columns = list(models[0].model_dump())
    names = [sql.Identifier(c) for c in columns]
    updates = [sql.SQL("{} = EXCLUDED.{}").format(n, n) for n in names if n != names[0]]
    statement = sql.SQL("INSERT INTO twiggy.{} ({}) VALUES ({}) ON CONFLICT(id) DO UPDATE SET {}").format(
        sql.Identifier(table), sql.SQL(",").join(names),
        sql.SQL(",").join(sql.Placeholder() for _ in names), sql.SQL(",").join(updates),
    )
    cur.executemany(statement, [tuple(getattr(x, k) for k in columns) for x in models])


def main():
    catalogue = load_catalogue()
    with psycopg.connect(setting("DATABASE_URL"), prepare_threshold=None) as db, db.cursor() as cur:
        cur.execute((ROOT / "app/schema.sql").read_text(encoding="utf-8"))
        upsert(cur, "restaurants", catalogue.restaurants)
        upsert(cur, "dishes", catalogue.dishes)
        counts = cur.execute("SELECT (SELECT count(*) FROM twiggy.restaurants), "
                             "(SELECT count(*) FROM twiggy.dishes)").fetchone()
        if counts != (120, 3000):
            raise RuntimeError("Unexpected extra catalogue rows. Use a fresh project database.")
    print("PostgreSQL seed complete. 120 restaurants, 3000 dishes. User records retained.")


if __name__ == "__main__":
    main()

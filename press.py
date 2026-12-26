"""A versioned SQL edition, published by compare-and-swap on a private blob."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
import zlib
import sqlite3
from contextlib import closing
from ledger import unpack, clock

HERE = Path(__file__).parent
CREATE = (HERE / "press.sql").read_text()
REPORT = (HERE / "queries.sql").read_text().strip().rstrip(";").split(";")


def analytical(path):
    import duckdb
    return duckdb.connect(str(path), config={"threads":2, "memory_limit":"256MB",
                           "enable_external_access":False})


@contextmanager
def edition(path, existing):
    fallback = None
    payload = zlib.decompress(existing) if existing else b""
    if payload:
        path.write_bytes(payload)
    if payload.startswith(b"SQLite format 3"):
        db, engine = sqlite3.connect(path), "SQLite"
    else:
        try:
            db, engine = analytical(path), "DuckDB"
        except Exception as err:
            # Only a new, empty edition may choose a portable backend.
            # Never reinterpret or replace an existing file after a failed open.
            if existing:
                raise
            fallback = type(err).__name__
            db, engine = sqlite3.connect(path.with_suffix(".sqlite")), "SQLite"
    active = path.with_suffix(".sqlite") if fallback else path
    with closing(db):
        if engine == "SQLite":
            db.execute("PRAGMA foreign_keys = ON")
        if not existing:
            for statement in CREATE.strip().rstrip(";").split(";"):
                db.execute(statement)
        yield db, engine, active, fallback


def append(db, key, row):
    p = unpack(row)
    s = p["lengths"]
    db.execute("INSERT INTO captions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
               [key, row["Source"], row["Entered"], row["Bytes"], p["count"],
                p["phrases"], p["characters"], p["lines"], s["mean"], s["median"], s["sd"]])
    for kind in ("words", "starts"):
        counts = p[kind]
        if counts:
            items = list(counts.items())
            for offset in range(0, len(items), 200):
                part = items[offset:offset+200]
                marks = ",".join(["(?,?,?,?)"] * len(part))
                params = [field for word, n in part for field in (key, kind, word, n)]
                db.execute("INSERT INTO terms VALUES " + marks, params)


def publish(store, mode):
    for attempt in range(3):
        version, contents = store.fetch("warehouse")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "desk.duckdb"
            with edition(path, contents) as (db, engine, active, reason):
                known = {x[0] for x in db.execute("SELECT id FROM captions").fetchall()}
                batch = sorted(set(store.ready()) - known)[:32]
                db.execute("BEGIN")
                for key in batch:
                    append(db, key, store.fetch(key)[1])
                db.execute("""INSERT INTO runs
                    SELECT coalesce(max(seq),0)+1,?,?,?,? FROM runs""",
                    [clock(), mode, len(batch), len(known)+len(batch)])
                db.execute("COMMIT")
            # Close DuckDB first. A concurrent winner makes us rebase the delta.
            if store.put("warehouse", version, zlib.compress(active.read_bytes(), 2)):
                return len(batch)
    raise TimeoutError("Another edition is being saved. Please retry.")


def read(store):
    _, payload = store.fetch("warehouse")
    with TemporaryDirectory() as folder:
        with edition(Path(folder)/"desk.duckdb", payload) as (db, engine, _, reason):
            data = dict(engine=engine, fallback=reason)
            for key, sql in zip(("totals","space","terms","runs"), REPORT):
                cursor = db.execute(sql)
                fields = [d[0] for d in cursor.description]
                data[key] = [dict(zip(fields, row)) for row in cursor.fetchall()]
            data["totals"] = data["totals"][0]
            return data

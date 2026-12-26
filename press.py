"""A columnar release, published by compare-and-swap on a private blob."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
import zlib
from ledger import unpack, clock

HERE = Path(__file__).parent
CREATE = (HERE / "press.sql").read_text()
REPORT = (HERE / "queries.sql").read_text().strip().rstrip(";").split(";")


@contextmanager
def edition(path, existing):
    import duckdb
    if existing:
        path.write_bytes(zlib.decompress(existing))
    with duckdb.connect(str(path), config={"threads":2, "memory_limit":"384MB"}) as db:
        if not existing:
            db.execute(CREATE)
        yield db


def append(db, key, row):
    p = unpack(row)
    s = p["lengths"]
    db.execute("INSERT INTO captions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
               [key, row["Source"], row["Entered"], row["Bytes"], p["count"],
                p["phrases"], p["characters"], p["lines"], s["mean"], s["median"], s["sd"]])
    for kind in ("words", "starts"):
        counts = p[kind]
        if counts:
            db.execute("INSERT INTO terms SELECT ?, ?, unnest(?), unnest(?)",
                       [key, kind, list(counts), list(counts.values())])


def publish(store, mode):
    for attempt in range(3):
        version, contents = store.fetch("warehouse")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "desk.duckdb"
            with edition(path, contents) as db:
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
            if store.put("warehouse", version, zlib.compress(path.read_bytes(), 2)):
                return len(batch)
    raise TimeoutError("Another edition is being saved. Please retry.")


def read(store):
    _, payload = store.fetch("warehouse")
    with TemporaryDirectory() as folder:
        with edition(Path(folder)/"desk.duckdb", payload) as db:
            data = {}
            for key, sql in zip(("totals","space","terms","runs"), REPORT):
                cursor = db.execute(sql)
                fields = [d[0] for d in cursor.description]
                data[key] = [dict(zip(fields, row)) for row in cursor.fetchall()]
            data["totals"] = data["totals"][0]
            return data

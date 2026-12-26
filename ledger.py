"""The same optimistic write rule protects analysis and edition publication."""
from threading import RLock
from time import time, monotonic, sleep
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4
import json
import zlib
from copydesk import scan


def clock():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Memory:
    def __init__(self):
        self.lock = RLock()
        self.values = {}

    def fetch(self, key):
        with self.lock:
            return self.values.get(key, (None, None))

    def put(self, key, version, value):
        with self.lock:
            if version != self.fetch(key)[0]:
                return False
            self.values[key] = ((version or 0) + 1, value)
            return True

    def ready(self):
        with self.lock:
            return [k for k, (_, row) in self.values.items()
                    if k != "warehouse" and row.get("Status") == "ready"]


def unpack(row):
    return json.loads(zlib.decompress(row["Record"]))


def analyse(store, name, raw, wait=15):
    digest = sha256(raw).hexdigest()
    limit = monotonic() + wait
    while monotonic() < limit:
        version, row = store.fetch(digest)
        if row and row["Status"] == "ready":
            return digest, True, unpack(row)
        if row and row["Until"] > time():
            sleep(.09)
            continue
        owner = uuid4().hex
        claim = dict(Status="busy", Until=time()+60, Owner=owner)
        if not store.put(digest, version, claim):
            continue
        # A fresh ETag is required even if this caller won the initial insert.
        lease, reservation = store.fetch(digest)
        if reservation.get("Owner") != owner:
            continue
        try:
            profile = scan(raw)
            packed = zlib.compress(json.dumps(profile, ensure_ascii=False).encode())
            if len(packed) > 60000:
                raise ValueError("Caption vocabulary exceeds storage limit")
        except Exception:
            store.put(digest, lease, {"Status":"retry", "Until":0.0})
            raise
        result = dict(Status="ready", Source=name, Entered=clock(),
                      Bytes=len(raw), Record=packed)
        if store.put(digest, lease, result):
            return digest, False, unpack(result)
    raise TimeoutError("Caption still being checked. Retry shortly.")

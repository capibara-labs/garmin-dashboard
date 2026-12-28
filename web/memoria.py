"""In-process copy of each person's computed base data.json (the `cache_data` rows), so a repeated read does not pull ~30 KB of JSON
per person from the database. It only saves a read: whether a copy is still good is decided by the `huella` the caller just read
from the database, so a restart or several instances stay correct by construction.

One store per engine (a test app has its own engine, so nothing leaks between apps). Values are zlib-compressed JSON and every read
decodes a fresh object, so nobody can change the shared copy. Total size is bounded; the least recently used person goes out first."""
import json
import threading
import weakref
import zlib
from collections import OrderedDict

MAX_BYTES = 24 * 1024 * 1024


class Store:
    def __init__(self, max_bytes: int = MAX_BYTES):
        self.max_bytes = max_bytes
        self._lock = threading.Lock()
        self._items: OrderedDict = OrderedDict()   # user id -> (huella, calculado, blob)
        self._bytes = 0

    def has(self, uid: int) -> bool:
        with self._lock:
            return uid in self._items

    def get(self, uid: int, huella: str):
        """(data, calculado) when the stored copy has exactly this huella, else None. A different huella drops the copy."""
        with self._lock:
            item = self._items.get(uid)
            if item is None:
                return None
            if item[0] != huella:
                self._drop_locked(uid)
                return None
            self._items.move_to_end(uid)
            blob = item[2]
            calculado = item[1]
        return json.loads(zlib.decompress(blob)), calculado

    def put(self, uid: int, huella: str, calculado, data: dict) -> None:
        try:
            blob = zlib.compress(json.dumps(data).encode())
        except (TypeError, ValueError):
            self.drop(uid)
            return
        with self._lock:
            self._drop_locked(uid)
            if len(blob) > self.max_bytes:
                return
            self._items[uid] = (huella, calculado, blob)
            self._bytes += len(blob)
            while self._bytes > self.max_bytes and self._items:
                self._drop_locked(next(iter(self._items)))

    def drop(self, uid: int) -> None:
        with self._lock:
            self._drop_locked(uid)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._bytes = 0

    def _drop_locked(self, uid: int) -> None:
        item = self._items.pop(uid, None)
        if item is not None:
            self._bytes -= len(item[2])

    def size(self) -> int:
        with self._lock:
            return self._bytes


_stores: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()
_registry_lock = threading.Lock()


def de(db) -> Store:
    """The store of the engine this session is bound to."""
    engine = db.get_bind()
    with _registry_lock:
        store = _stores.get(engine)
        if store is None:
            store = _stores[engine] = Store()
        return store


def olvidar(db, *uids: int) -> None:
    """Drop the copies of these people (account deleted or merged, data erased, cache row deleted to force a recompute)."""
    store = de(db)
    for uid in uids:
        store.drop(uid)

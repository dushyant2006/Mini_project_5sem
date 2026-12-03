import hashlib
import json
import os
import tempfile
import threading
import time

from pathlib import Path


CACHE_SCHEMA = "v5.1"

MAX_ENTRY_BYTES = 10_000_000
MAX_ENTRIES = 1000

LOCKS = [threading.RLock() for _ in range(64)]
CLEANUP_LOCK = threading.Lock()


def cache_directory():
    return Path(
        os.getenv(
            "CODEDRIFT_CACHE_DIR",
            str(Path.home() / ".codedrift" / "cache")
        )
    )


def cache_enabled():
    return os.getenv(
        "CODEDRIFT_CACHE_ENABLED", "0"
    ) == "1"


def cached_call(namespace, key, loader, ttl, cacheable=None):

    if not cache_enabled():
        return loader()

    if namespace not in {"registry", "osv", "ast"}:
        raise ValueError("Invalid cache namespace")

    encoded = json.dumps(
        [CACHE_SCHEMA, namespace, key],
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")

    digest = hashlib.sha256(encoded).hexdigest()

    directory = cache_directory() / namespace
    path = directory / f"{digest}.json"

    lock = LOCKS[int(digest[:8], 16) % len(LOCKS)]

    with lock:

        try:
            if path.stat().st_size <= MAX_ENTRY_BYTES:

                entry = json.loads(
                    path.read_text(encoding="utf-8")
                )

                age = time.time() - entry["created"]

                if 0 <= age < ttl:
                    return entry["value"]

        except (OSError, ValueError, KeyError, TypeError):
            pass

        value = loader()

        if cacheable is not None and not cacheable(value):
            return value

        temporary = None

        try:
            payload = json.dumps({
                "created": time.time(),
                "value": value
            }, ensure_ascii=False).encode("utf-8")

            if len(payload) > MAX_ENTRY_BYTES:
                return value

            directory.mkdir(parents=True, exist_ok=True)

            with tempfile.NamedTemporaryFile(
                dir=directory,
                delete=False
            ) as file:
                temporary = Path(file.name)
                file.write(payload)

            os.replace(temporary, path)

            with CLEANUP_LOCK:

                entries = sorted(
                    directory.glob("*.json"),
                    key=lambda item: item.stat().st_mtime
                )

                for old in entries[:-MAX_ENTRIES]:
                    old.unlink(missing_ok=True)

        except (OSError, ValueError, TypeError):
            pass

        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass

        return value

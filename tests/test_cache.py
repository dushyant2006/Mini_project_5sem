import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from codedrift.core.cache import cached_call


@pytest.fixture(autouse=True)
def configure_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEDRIFT_CACHE_ENABLED", "1")
    monkeypatch.setenv("CODEDRIFT_CACHE_DIR", str(tmp_path))


def test_cache_hit():

    calls = []

    def loader():
        calls.append(1)
        return {"version": "2.0.0"}

    first = cached_call("registry", ["flask"], loader, 60)
    second = cached_call("registry", ["flask"], loader, 60)

    assert first == second
    assert len(calls) == 1


def test_expired_cache():

    calls = []

    def loader():
        calls.append(1)
        return len(calls)

    cached_call("registry", ["flask"], loader, 60)

    result = cached_call("registry", ["flask"], loader, 0)

    assert result == 2


def test_failed_request_not_cached():

    def loader():
        raise RuntimeError("Network error")

    with pytest.raises(RuntimeError):
        cached_call("osv", ["flask"], loader, 60)

    result = cached_call(
        "osv", ["flask"], lambda: [], 60
    )

    assert result == []


def test_incomplete_ast_not_cached():

    incomplete = {"comparison_status": "incomplete"}
    completed = {"comparison_status": "completed"}

    predicate = lambda result: (
        result["comparison_status"] == "completed"
    )

    cached_call(
        "ast", ["flask"], lambda: incomplete, 60, predicate
    )

    result = cached_call(
        "ast", ["flask"], lambda: completed, 60, predicate
    )

    assert result == completed


def test_concurrent_cache_requests():

    calls = []

    def loader():
        calls.append(1)
        time.sleep(0.05)
        return {"version": "2.0.0"}

    def request(_):
        return cached_call(
            "registry", ["flask"], loader, 60
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(request, range(8)))

    assert len(calls) == 1
    assert all(result == results[0] for result in results)


def test_disabled_cache(monkeypatch):

    monkeypatch.setenv("CODEDRIFT_CACHE_ENABLED", "0")

    assert cached_call(
        "registry", ["flask"], lambda: 1, 60
    ) == 1

    assert cached_call(
        "registry", ["flask"], lambda: 2, 60
    ) == 2

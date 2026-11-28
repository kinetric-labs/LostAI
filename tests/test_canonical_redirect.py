"""대표 주소로 보내기 (옛 Railway 주소 → 팀 도메인). author: Mal-Mi-Jal

CANONICAL_HOST가 있을 때만, 옛 *.up.railway.app 주소와 대표 주소의 http 요청만 https 대표 주소로 308.
그 밖(각자 PC, 터널, /health, 이미 https 대표 주소)은 그대로 통과해야 한다.
"""
import os

os.environ.setdefault("AGENT_MODE", "MOCK")

import pytest
from fastapi.testclient import TestClient

CANON = "lostai.kinetriclabs.com"
OLD = "lostai-production.up.railway.app"


@pytest.fixture
def client():
    from server import app as app_mod
    with TestClient(app_mod.app, follow_redirects=False) as c:
        yield c


@pytest.fixture
def canonical(monkeypatch):
    monkeypatch.setenv("CANONICAL_HOST", CANON)


def get(client, path, host, **headers):
    return client.get(path, headers={"host": host, **headers})


def test_no_env_means_no_redirect(client, monkeypatch):
    monkeypatch.delenv("CANONICAL_HOST", raising=False)
    r = get(client, "/api/state", OLD)
    assert r.status_code == 200


def test_old_railway_address_goes_to_canonical_with_path_and_query(client, canonical):
    r = get(client, "/api/state?x=1&y=2", OLD)
    assert r.status_code == 308
    assert r.headers["location"] == f"https://{CANON}/api/state?x=1&y=2"


def test_post_keeps_method_with_308(client, canonical):
    r = client.post("/api/join", json={"name": "Ines"}, headers={"host": OLD})
    assert r.status_code == 308  # 301/302면 브라우저가 GET으로 바꿔 버린다
    assert r.headers["location"] == f"https://{CANON}/api/join"


def test_old_address_root_page(client, canonical):
    r = get(client, "/", OLD)
    assert r.status_code == 308
    assert r.headers["location"] == f"https://{CANON}/"


def test_health_is_never_redirected(client, canonical):
    r = get(client, "/health", OLD)
    assert r.status_code == 200 and r.json()["ok"] is True


def test_canonical_https_passes(client, canonical):
    r = get(client, "/api/state", CANON, **{"x-forwarded-proto": "https"})
    assert r.status_code == 200


def test_canonical_plain_http_goes_to_https(client, canonical):
    r = get(client, "/api/state", CANON, **{"x-forwarded-proto": "http"})
    assert r.status_code == 308
    assert r.headers["location"] == f"https://{CANON}/api/state"


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "something.trycloudflare.com", "testserver"])
def test_other_hosts_untouched(client, canonical, host):
    # 각자 PC·터널 시연은 대표 주소를 몰라도 되어야 한다
    r = get(client, "/api/state", host, **{"x-forwarded-proto": "http"})
    assert r.status_code == 200


def test_host_match_ignores_case_and_port(client, monkeypatch):
    monkeypatch.setenv("CANONICAL_HOST", "  LostAI.KinetricLabs.com ")
    r = get(client, "/api/state", "LOSTAI-PRODUCTION.UP.RAILWAY.APP:443")
    assert r.status_code == 308
    assert r.headers["location"] == f"https://{CANON}/api/state"

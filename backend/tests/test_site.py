"""Déploiement en un seul service : /api + frontend compilé, en-têtes de sécurité."""
import pytest
from fastapi.testclient import TestClient

from auth_kit import AuthSettings
from auth_kit.adapters import MemoryEmailSender, NoRateLimiter

from fakejob.config import AppSettings
from fakejob.site import create_site

INDEX = "<!doctype html><html><head><script>var t=1</script></head><body><div id=root></div></body></html>"


@pytest.fixture
def site(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(INDEX, encoding="utf-8")
    (tmp_path / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    return TestClient(create_site(
        env_file=None,
        dist=tmp_path,
        app_settings=AppSettings(_env_file=None, DATABASE_URL=f"sqlite:///{tmp_path / 'site.db'}", API_DOCS=False),
        auth_settings=AuthSettings(_env_file=None, secret_key="k" * 40, cookie_secure=True),
        email=MemoryEmailSender(),
        rate_limiter=NoRateLimiter(),
    ))


def test_api_sous_api(site):
    r = site.post("/api/jobs/classify", json={})
    assert r.status_code == 401 and r.json()["code"] == "not_authenticated"


def test_routes_react_renvoient_index(site):
    for path in ("/", "/analyse", "/admin/security", "/verify-email?token=x&type=login"):
        r = site.get(path)
        assert r.status_code == 200 and "<div id=root>" in r.text, path
        assert r.headers["cache-control"] == "no-cache"


def test_assets_en_cache_long(site):
    r = site.get("/assets/index-abc123.js")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    assert site.get("/assets/ancien-123.js").status_code == 404


def test_en_tetes_de_securite(site):
    h = site.get("/analyse").headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert "'sha256-" in h["content-security-policy"]          # script inline du thème autorisé par empreinte
    assert "'unsafe-inline'" not in h["content-security-policy"].split("script-src")[1].split(";")[0]
    assert h["x-frame-options"] == "DENY" and h["referrer-policy"] == "no-referrer"
    assert "max-age" in h["strict-transport-security"]
    assert "content-security-policy" in site.get("/api/auth/config").headers


def test_swagger_desactive_en_production(site):
    assert site.get("/api/docs").status_code == 404
    assert site.get("/api/openapi.json").status_code == 404


def test_sans_frontend_compile(tmp_path):
    with pytest.raises(RuntimeError):
        create_site(env_file=None, dist=tmp_path / "absent")

"""Intégration d'auth-kit : rôles du projet, fonctionnalités, journal consultable par l'admin seulement."""
from tests.conftest import login, make_user


def test_roles_du_projet(client, outbox):
    make_user("root", role="admin")
    roles = client.get("/admin/roles", headers=login(client, outbox, "root")).json()
    assert {r["name"]: r["permissions"] for r in roles} == {
        "admin": ["jobs:classify", "security:read", "users:manage"],
        "user": ["jobs:classify"],
    }


def test_toutes_les_fonctionnalites_du_kit(client):
    config = client.get("/auth/config").json()
    assert config["features"] == ["admin", "audit", "devices", "password_reset", "register"]
    assert config["login_email_required"] is True   # second facteur : lien par email


def test_journal_reserve_a_l_admin(client, outbox):
    make_user("alice")
    make_user("root", role="admin")
    assert client.get("/admin/security-events", headers=login(client, outbox)).status_code == 403
    assert client.get("/admin/users", headers=login(client, outbox)).status_code == 403
    r = client.get("/admin/security-events", headers=login(client, outbox, "root"), params={"event": "permission_denied"})
    assert r.status_code == 200 and r.json()["total"] == 2


def test_contrat_openapi_a_jour():
    """frontend/openapi.json doit suivre le backend : python -m fakejob.openapi ../frontend/openapi.json"""
    from pathlib import Path

    from fakejob.openapi import build_openapi, dump

    path = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"
    assert path.read_text(encoding="utf-8") == dump(build_openapi()), "contrat périmé : régénérer openapi.json et api.gen.ts"

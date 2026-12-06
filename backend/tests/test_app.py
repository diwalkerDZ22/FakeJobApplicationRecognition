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


def test_cli_create_user(tmp_path, monkeypatch, capsys):
    """Commandes de démo sur une base SQLite neuve."""
    from auth_kit.models import Base
    from auth_kit.db import create_engine_from_url

    from fakejob import cli

    db_url = f"sqlite:///{tmp_path / 'cli.db'}"
    Base.metadata.create_all(create_engine_from_url(db_url))
    env = tmp_path / ".env"
    env.write_text(f"DATABASE_URL={db_url}\nAUTH_SECRET_KEY={'k' * 40}\nEMAIL_BACKEND=console\n", encoding="utf-8")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert cli.main(["--env-file", str(env), "seed-roles"]) == 0
    assert cli.main(["--env-file", str(env), "create-user", "demo", "demo@example.com"]) == 0
    assert "Mot de passe" in capsys.readouterr().out
    assert cli.main(["--env-file", str(env), "create-user", "demo", "autre@example.com"]) == 1
    assert cli.main(["--env-file", str(env), "create-user", "x", "x@example.com", "--role", "chef"]) == 1
    assert cli.main(["--env-file", str(env), "promote", "demo"]) == 0


def test_emails_de_demo_logs_et_resend():
    from auth_kit.adapters import MemoryEmailSender
    from auth_kit.ports import EmailMessage

    from fakejob.main import DemoEmailSender

    class Refuse:
        def send(self, message):
            raise RuntimeError("Resend : adresse non autorisée en mode test")

    message = EmailMessage(to="demo@example.com", subject="s", text="t", html="h", purpose="login")
    # Resend refuse : le lien est quand même dans les logs, l'envoi compte comme réussi
    logs = MemoryEmailSender()
    assert DemoEmailSender(Refuse(), logs).send(message) is True and logs.outbox == [message]
    # Resend accepte : le mail part ET le lien est dans les logs
    mail, logs = MemoryEmailSender(), MemoryEmailSender()
    assert DemoEmailSender(mail, logs).send(message) is True
    assert mail.outbox == [message] and logs.outbox == [message]

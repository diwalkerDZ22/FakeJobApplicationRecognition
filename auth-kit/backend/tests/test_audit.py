"""Journal de sécurité : événements enregistrés, consultation par l'admin, extension par le projet."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from auth_kit import AuthKit
from auth_kit.adapters import MemoryEmailSender, NoRateLimiter
from auth_kit.db import session_dependency
from auth_kit.models import SecurityEvent, User, UserSession
from tests.conftest import (
    CSRF, PASSWORD, SessionLocal, app, bearer, limiter, link_token, login, make_user, settings,
)


def _events(db, event: str | None = None) -> list[SecurityEvent]:
    db.expire_all()
    query = db.query(SecurityEvent).order_by(SecurityEvent.id)
    if event:
        query = query.filter(SecurityEvent.event == event)
    return query.all()


def _admin_tokens(client, outbox) -> dict:
    make_user("root", role="admin")
    return login(client, outbox, "root")


def test_connexion_reussie_journalisee(client, outbox, db):
    alice = make_user("alice")
    login(client, outbox)
    names = [e.event for e in _events(db)]
    assert names == ["login_link_sent", "login_success"]
    success = _events(db, "login_success")[0]
    assert success.user_id == alice and success.level == "info"
    assert success.ip == "testclient" and success.details == {"method": "email_link"}


def test_echecs_de_connexion(client, db):
    alice = make_user("alice")
    client.post("/auth/token", data={"username": "alice", "password": "mauvais-mot-de-passe"})
    client.post("/auth/token", data={"username": "inconnu", "password": "mauvais-mot-de-passe"})
    known, unknown = _events(db, "login_failed")
    assert (known.user_id, known.details, known.level) == (alice, {"reason": "bad_password"}, "warning")
    # Identifiant inexistant : rien de rattaché, et le username tapé n'est pas stocké
    assert unknown.user_id is None and unknown.details == {"reason": "unknown_user"}
    assert "inconnu" not in json.dumps([e.details for e in _events(db)])


def test_connexion_refusee_compte_desactive(client, db):
    make_user("alice", disabled=True)
    client.post("/auth/token", data={"username": "alice", "password": PASSWORD})
    assert _events(db, "login_refused")[0].details == {"reason": "disabled"}


def test_ce_n_est_pas_moi_critique(client, outbox, db):
    make_user("alice")
    client.post("/auth/token", data={"username": "alice", "password": PASSWORD})
    client.post("/auth/login/deny", json={"token": link_token(outbox)})
    assert _events(db, "login_denied")[0].level == "critical"


def test_inscription_et_verification(client, outbox, db):
    client.post("/auth/register", json={"username": "bob", "email": "bob@example.com", "password": PASSWORD})
    client.post("/auth/verify", json={"token": link_token(outbox)})
    assert [e.event for e in _events(db)] == ["register", "email_verified"]
    # Jamais d'email dans le journal
    assert "bob@example.com" not in json.dumps([e.details for e in _events(db)])


def test_mot_de_passe_change_et_echec(client, outbox, db):
    make_user("alice")
    tokens = login(client, outbox)
    client.post("/auth/password/change", headers=bearer(tokens),
                json={"current_password": "faux-mot-de-passe", "new_password": "nouveau-mot-de-passe-solide"})
    client.post("/auth/password/change", headers=bearer(tokens),
                json={"current_password": PASSWORD, "new_password": "nouveau-mot-de-passe-solide"})
    assert len(_events(db, "password_change_failed")) == 1
    assert len(_events(db, "password_changed")) == 1


def test_reutilisation_du_refresh_token_critique(client, outbox, db):
    make_user("alice")
    login(client, outbox)
    stolen = client.cookies.get("refresh_token")
    client.post("/auth/refresh", headers=CSRF)
    db.query(UserSession).update({"rotated_at": datetime.now(timezone.utc) - timedelta(minutes=5)})
    db.commit()
    TestClient(app, cookies={"refresh_token": stolen}).post("/auth/refresh", headers=CSRF)
    event = _events(db, "refresh_reuse")[0]
    assert event.level == "critical" and "session_id" in event.details


def test_deconnexion_journalisee(client, outbox, db):
    make_user("alice")
    login(client, outbox)
    client.post("/auth/logout", headers=CSRF)
    assert len(_events(db, "logout")) == 1


def test_permission_refusee_journalisee(client, outbox, db):
    alice = make_user("alice")
    tokens = login(client, outbox)
    r = client.get("/admin/security-events", headers=bearer(tokens))
    assert r.status_code == 403 and r.json()["code"] == "permission_denied"
    event = _events(db, "permission_denied")[0]
    assert event.user_id == alice
    assert event.details == {"permission": "security:read", "path": "/admin/security-events"}


def test_modification_par_l_admin(client, outbox, db):
    root_tokens = _admin_tokens(client, outbox)
    alice = make_user("alice")
    client.patch(f"/admin/users/{alice}", headers=bearer(root_tokens), json={"role": "admin", "disabled": True})
    event = _events(db, "user_updated")[0]
    assert event.user_id == alice and event.actor.username == "root"
    assert event.details == {"role": {"from": "user", "to": "admin"}, "disabled": {"from": False, "to": True}}


def test_consultation_filtres_et_pagination(client, outbox, db):
    tokens = _admin_tokens(client, outbox)
    alice = make_user("alice")
    for _ in range(3):
        client.post("/auth/token", data={"username": "alice", "password": "mauvais-mot-de-passe"})

    r = client.get("/admin/security-events", headers=bearer(tokens))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 5   # login_link_sent + login_success de root, 3 échecs d'alice
    first = body["items"][0]
    # Le plus récent d'abord, avec le nom du compte
    assert first["event"] == "login_failed" and first["username"] == "alice" and first["user_id"] == alice

    def get(**params):
        return client.get("/admin/security-events", headers=bearer(tokens), params=params).json()

    assert get(event="login_failed")["total"] == 3
    assert get(level="warning")["total"] == 3
    assert get(user_id=alice, limit=2)["items"].__len__() == 2
    assert get(since=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())["total"] == 0
    r = client.get("/admin/security-events", headers=bearer(tokens), params={"level": "grave"})
    assert r.status_code == 422


def test_rate_limit_journalise_une_fois_par_minute(client, db):
    make_user("alice")
    limiter.enabled = True
    for _ in range(15):   # limite login : 10 / 15 min par IP
        client.post("/auth/token", data={"username": "alice", "password": "mauvais-mot-de-passe"})
    events = _events(db, "rate_limited")
    assert len(events) == 1 and events[0].details == {"limit": "login", "path": "/auth/token"}


def _kit(**kwargs) -> AuthKit:
    return AuthKit(
        settings=settings,
        get_db=session_dependency(SessionLocal),
        email=MemoryEmailSender(),
        rate_limiter=NoRateLimiter(),
        **kwargs,
    )


def test_fonctionnalite_audit_desactivee(db):
    kit = _kit(features={"admin"})
    app_ = FastAPI()
    kit.install(app_)
    client = TestClient(app_)
    make_user("alice")
    client.post("/auth/token", data={"username": "alice", "password": "mauvais-mot-de-passe"})
    assert _events(db) == []
    assert client.get("/admin/security-events").status_code == 404
    assert client.get("/admin/users").json()["code"] == "not_authenticated"   # l'admin reste monté


def test_evenements_du_projet(db):
    kit = _kit()
    app_ = FastAPI()
    kit.install(app_)

    @app_.post("/jobs/classify")
    def classify(request: Request, user: User = Depends(kit.current_user), db: Session = Depends(kit.deps.get_db)):
        kit.record_event(db, "job_classified", user=user, request=request, details={"label": "fraudulent"})
        return {"ok": True}

    client = TestClient(app_)
    alice = make_user("alice")
    outbox = kit.ctx.email.outbox
    tokens = login(client, outbox)
    assert client.post("/jobs/classify", headers=bearer(tokens)).status_code == 200
    event = _events(db, "job_classified")[0]
    assert (event.user_id, event.level, event.details, event.ip) == (alice, "info", {"label": "fraudulent"}, "testclient")

    with pytest.raises(ValueError):
        kit.record_event(db, "job_classified", level="grave")


def test_nettoyage_du_journal(db):
    kit = _kit()
    kit.record_event(db, "ancien")
    kit.record_event(db, "recent")
    db.query(SecurityEvent).filter(SecurityEvent.event == "ancien").update(
        {"created_at": datetime.now(timezone.utc) - timedelta(days=100)}, synchronize_session=False
    )
    db.commit()
    assert kit.cleanup_security_events(db) == 1   # 90 jours par défaut
    assert [e.event for e in _events(db)] == ["recent"]

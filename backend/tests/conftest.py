"""Application de test : base SQLite temporaire, mails en mémoire, rate-limit coupé, classifieur fixé."""
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from auth_kit import AuthSettings
from auth_kit.adapters import LimitsRateLimiter, MemoryEmailSender
from auth_kit.models import Base, EmailVerification, Role, User
from auth_kit.security import get_password_hash

from fakejob.config import AppSettings
from fakejob.jobs.classifier import Prediction
from fakejob.main import create_app

PASSWORD = "cheval-batterie-agrafe"
CSRF = {"X-CSRF-Protection": "1"}

_DB_PATH = os.path.join(tempfile.mkdtemp(prefix="fakejob-tests-"), "test.db")


class FixedClassifier:
    """Score choisi par le test (le classifieur aléatoire est testé à part)."""
    version = "test-v1"

    def __init__(self):
        self.score = 0.1
        self.fail = False

    def predict(self, offer):
        if self.fail:
            raise RuntimeError("modèle en panne")
        return Prediction(score=self.score, reasons=["raison de test"])


classifier = FixedClassifier()
email_sender = MemoryEmailSender()
limiter = LimitsRateLimiter("memory://", enabled=False)

app = create_app(
    env_file=None,
    app_settings=AppSettings(_env_file=None, DATABASE_URL=f"sqlite:///{_DB_PATH}", PASSWORD_BREACH_CHECK=False),
    auth_settings=AuthSettings(
        _env_file=None,
        secret_key="cle-de-test-uniquement-pour-pytest-0123456789",
        cookie_secure=False,
    ),
    classifier=classifier,
    email=email_sender,
    rate_limiter=limiter,
)
kit = app.state.auth_kit
SessionLocal = sessionmaker(bind=app.state.engine, autoflush=False)


@pytest.fixture(autouse=True)
def database():
    Base.metadata.drop_all(app.state.engine)
    Base.metadata.create_all(app.state.engine)
    db = SessionLocal()
    kit.seed_roles(db)
    db.close()
    classifier.score, classifier.fail = 0.1, False
    limiter.reset()
    limiter.enabled = False
    email_sender.outbox.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def outbox():
    return email_sender.outbox


def make_user(username="alice", role="user", verified=True) -> int:
    db = SessionLocal()
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password=get_password_hash(PASSWORD),
        role_id=db.query(Role).filter(Role.name == role).one().id,
        is_verified=verified,
        disabled=False,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def link_token(outbox) -> str:
    match = re.search(r"token=([A-Za-z0-9_-]+)", outbox[-1].text)
    assert match, "aucun lien dans le dernier mail"
    return match.group(1)


def login(client, outbox, username="alice") -> dict:
    """Connexion complète : mot de passe, clic sur le lien reçu par email, récupération des tokens."""
    db = SessionLocal()
    db.query(EmailVerification).filter(EmailVerification.purpose == "login").update(
        {"created_at": datetime.now(timezone.utc) - timedelta(minutes=5)}, synchronize_session=False
    )
    db.commit()
    db.close()
    r = client.post("/auth/token", data={"username": username, "password": PASSWORD})
    assert r.status_code == 202, r.json()
    attempt_id = r.json()["attempt_id"]
    assert client.post("/auth/verify", json={"token": link_token(outbox)}).status_code == 200
    r = client.post("/auth/login/claim", json={"attempt_id": attempt_id})
    assert r.status_code == 200, r.json()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

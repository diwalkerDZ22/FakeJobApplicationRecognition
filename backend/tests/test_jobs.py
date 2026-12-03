"""Analyse des offres : contrat, RBAC, erreurs, journal de sécurité."""
from auth_kit.models import SecurityEvent

from fakejob.jobs.classifier import WARNING, RandomClassifier, classify
from fakejob.jobs.schemas import JobOfferIn
from tests.conftest import classifier, limiter, login, make_user

OFFER = {
    "title": "Développeur Python",
    "description": "Nous recherchons un développeur Python confirmé pour rejoindre notre équipe à Béjaïa.",
    "company_name": "",
    "contact_email": "  RH@Example.com ",
}


def test_sans_connexion_401(client):
    r = client.post("/jobs/classify", json=OFFER)
    assert r.status_code == 401 and r.json()["code"] == "not_authenticated"


def test_role_sans_permission_403(client, outbox, db):
    # Rôle sans jobs:classify (créé pour le test)
    from auth_kit.models import Role
    db.add(Role(name="lecteur", description="sans droit"))
    db.commit()
    make_user("bob", role="lecteur")
    r = client.post("/jobs/classify", json=OFFER, headers=login(client, outbox, "bob"))
    assert r.status_code == 403 and r.json()["code"] == "permission_denied"
    assert db.query(SecurityEvent).filter(SecurityEvent.event == "permission_denied").count() == 1


def test_offre_legitime(client, outbox):
    make_user("alice")
    classifier.score = 0.2
    r = client.post("/jobs/classify", json=OFFER, headers=login(client, outbox))
    assert r.status_code == 200
    body = r.json()
    assert body["label"] == "legit" and body["score"] == 0.2 and body["confidence"] == 0.8
    assert body["risk_level"] == "low" and body["model_version"] == "test-v1"
    # L'avertissement accompagne toujours le résultat, même (surtout) une offre « légitime »
    assert body["warning"] == WARNING and "garantie" in body["warning"]


def test_offre_frauduleuse(client, outbox):
    make_user("alice")
    classifier.score = 0.91
    body = client.post("/jobs/classify", json=OFFER, headers=login(client, outbox)).json()
    assert (body["label"], body["confidence"], body["risk_level"]) == ("fraudulent", 0.91, "high")


def test_admin_peut_analyser(client, outbox):
    make_user("root", role="admin")
    assert client.post("/jobs/classify", json=OFFER, headers=login(client, outbox, "root")).status_code == 200


def test_validation_au_format_du_kit(client, outbox):
    make_user("alice")
    r = client.post("/jobs/classify", json={"title": "X"}, headers=login(client, outbox))
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error" and "description" in body["fields"]


def test_modele_en_panne_503(client, outbox):
    make_user("alice")
    classifier.fail = True
    r = client.post("/jobs/classify", json=OFFER, headers=login(client, outbox))
    assert r.status_code == 503 and r.json()["code"] == "model_unavailable"


def test_rate_limit(client, outbox):
    make_user("alice")
    headers = login(client, outbox)
    limiter.enabled = True
    codes = [client.post("/jobs/classify", json=OFFER, headers=headers).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429


def test_analyse_journalisee_sans_le_texte(client, outbox, db):
    alice = make_user("alice")
    classifier.score = 0.7
    client.post("/jobs/classify", json=OFFER, headers=login(client, outbox))
    event = db.query(SecurityEvent).filter(SecurityEvent.event == "job_classified").one()
    assert event.user_id == alice
    assert event.details == {"label": "fraudulent", "score": 0.7, "model_version": "test-v1"}
    assert "Python" not in str(event.details)


def test_classifieur_aleatoire_au_format():
    offer = JobOfferIn(**OFFER)
    results = [classify(RandomClassifier(seed=s), offer) for s in range(20)]
    assert {r.label for r in results} == {"legit", "fraudulent"}
    for r in results:
        assert 0 <= r.score <= 1 and r.model_version == "aleatoire-v0" and r.warning == WARNING
        assert r.confidence == (r.score if r.label == "fraudulent" else round(1 - r.score, 2))


def test_champs_vides_et_email_normalises():
    offer = JobOfferIn(**OFFER)
    assert offer.company_name is None and offer.contact_email == "rh@example.com"

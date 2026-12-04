"""Chargement d'un vrai pipeline scikit-learn (MODEL_PATH)."""
from pathlib import Path

import joblib
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from fakejob.jobs.classifier import RandomClassifier, SklearnClassifier, classify, load_classifier
from fakejob.jobs.text import clean_text, offer_text
from fakejob.jobs.schemas import JobOfferIn

FAKE = "gagnez argent facile sans experience payer frais inscription whatsapp western union"
REAL = "developpeur python equipe produit experience django tests revue de code contrat cdi"


@pytest.fixture
def model_path(tmp_path):
    pipeline = make_pipeline(TfidfVectorizer(), LogisticRegression(class_weight="balanced"))
    pipeline.fit([FAKE, REAL] * 10, [1, 0] * 10)
    path = tmp_path / "tfidf-logreg-v1.joblib"
    joblib.dump(pipeline, path)
    return str(path)


def test_pipeline_charge_et_utilise(model_path):
    classifier = load_classifier(model_path)
    assert isinstance(classifier, SklearnClassifier) and classifier.version == "tfidf-logreg-v1"
    fake = classify(classifier, JobOfferIn(title="Travail facile", description=FAKE))
    real = classify(classifier, JobOfferIn(title="Développeur", description=REAL))
    assert fake.label == "fraudulent" and real.label == "legit"
    assert fake.model_version == "tfidf-logreg-v1" and fake.warning


def test_version_explicite(model_path):
    assert load_classifier(model_path, "v2-equipe").version == "v2-equipe"


def test_sans_model_path_aleatoire():
    assert isinstance(load_classifier(""), RandomClassifier)


def test_fichier_invalide_empeche_le_demarrage(tmp_path):
    path = tmp_path / "pas-un-modele.joblib"
    joblib.dump({"pas": "un modèle"}, path)
    with pytest.raises(TypeError):
        load_classifier(str(path))


def test_texte_donne_au_modele():
    # Mêmes champs qu'à l'entraînement (ml/train_model.py) ; benefits n'en fait pas partie
    offer = JobOfferIn(title="Titre", description="Une description assez longue.", requirements="Python", benefits="Tickets")
    assert offer_text(offer) == "Titre Une description assez longue. Python"
    assert clean_text("<b>Gagnez 500€</b> par JOUR !") == "gagnez  par jour "


# --- Modèle livré (backend/models, ml/train_model.py) -------------------------------------------

MODELS = Path(__file__).resolve().parents[1] / "models"


@pytest.fixture(scope="module")
def shipped():
    return load_classifier(str(MODELS / "model.pkl"), "tfidf-logreg-v1", str(MODELS / "vectorizer.pkl"))


def test_modele_livre_arnaque_evidente(shipped):
    offer = JobOfferIn(
        title="Data Entry Operator Needed Urgently!",
        description="Work from home. Earn $5000 per week. No experience required. Must send money via Western Union "
                    "or wire transfer to receive equipment kit. Contact via Telegram immediately.",
    )
    result = classify(shipped, offer)
    assert result.label == "fraudulent" and result.model_version == "tfidf-logreg-v1"


def test_modele_livre_offre_classique(shipped):
    offer = JobOfferIn(
        title="Senior Python Developer - Full Time",
        description="We are looking for a Software Engineer with 3+ years of experience in Flask, PostgreSQL and "
                    "Docker. Responsibilities include designing APIs, maintaining backend services and writing unit tests.",
        company_profile="We build software for healthcare providers across Europe.",
        requirements="Python, SQL, Git. Competitive salary, health insurance, paid time off.",
    )
    assert classify(shipped, offer).label == "legit"

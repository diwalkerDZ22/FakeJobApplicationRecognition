"""Chargement d'un vrai pipeline scikit-learn (MODEL_PATH)."""
import joblib
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from fakejob.jobs.classifier import RandomClassifier, SklearnClassifier, classify, load_classifier, offer_text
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
    offer = JobOfferIn(title="Titre", description="Une description assez longue.", benefits="Tickets resto")
    assert offer_text(offer) == "Titre Une description assez longue. Tickets resto"

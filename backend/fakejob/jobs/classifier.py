"""Classification des offres d'emploi.

Un classifieur fournit `version` et `predict(offer) -> Prediction` (probabilité de fraude).
classify() en tire la réponse complète : classe, confiance, niveau de risque, avertissement.

- RandomClassifier : score tiré au hasard, tant qu'aucun modèle n'est fourni.
- SklearnClassifier : modèle scikit-learn enregistré avec joblib (MODEL_PATH, VECTORIZER_PATH
  dans le .env), chargé une seule fois au démarrage. Voir docs/Integrer-le-modele.md.
"""
import logging
import random
from dataclasses import dataclass, field
from typing import Protocol

from fakejob.jobs.schemas import ClassificationOut, JobOfferIn
from fakejob.jobs.text import clean_text, offer_text

logger = logging.getLogger(__name__)

FRAUD_THRESHOLD = 0.5

WARNING = (
    "Cette analyse est une estimation automatique, pas une garantie. Une offre classée légitime "
    "peut quand même être une arnaque : ne payez jamais de frais pour un emploi et ne transmettez "
    "ni pièce d'identité ni coordonnées bancaires avant d'avoir vérifié l'employeur."
)


@dataclass(frozen=True)
class Prediction:
    score: float                                   # probabilité que l'offre soit frauduleuse, 0 à 1
    reasons: list[str] = field(default_factory=list)


class Classifier(Protocol):
    version: str

    def predict(self, offer: JobOfferIn) -> Prediction: ...


class RandomClassifier:
    """Réponse aléatoire, au format définitif : le frontend et le RBAC se testent sans le modèle."""

    version = "aleatoire-v0"

    def __init__(self, seed: int | None = None):
        self._random = random.Random(seed)

    def predict(self, offer: JobOfferIn) -> Prediction:
        return Prediction(
            score=self._random.random(),
            reasons=["Résultat de démonstration tiré au hasard : le modèle d'IA n'est pas encore intégré."],
        )


class SklearnClassifier:
    """Modèle scikit-learn chargé avec joblib, sous l'une des deux formes :

    - MODEL_PATH seul : un Pipeline complet (vectoriseur + classifieur) qui reçoit le texte brut ;
    - MODEL_PATH + VECTORIZER_PATH : classifieur et TfidfVectorizer séparés (modèle de Walid,
      ml/train_model.py). Le texte passe alors par clean_text(), comme à l'entraînement.

    predict_proba obligatoire ; la classe 1 (fraudulent = 1 dans EMSCAD) est la fraude.
    """

    def __init__(self, path: str, version: str | None = None, vectorizer_path: str | None = None):
        import joblib   # importé ici : l'application démarre sans scikit-learn si MODEL_PATH est vide

        self.model = joblib.load(path)
        self.vectorizer = joblib.load(vectorizer_path) if vectorizer_path else None
        if not hasattr(self.model, "predict_proba"):
            raise TypeError(f"{path} : le modèle doit avoir predict_proba (classifieur probabiliste)")
        if self.vectorizer is not None and not hasattr(self.vectorizer, "transform"):
            raise TypeError(f"{vectorizer_path} : le vectoriseur doit avoir transform")
        classes = list(getattr(self.model, "classes_", [0, 1]))
        if 1 not in classes:
            raise ValueError(f"{path} : classe 1 (frauduleuse) absente, classes = {classes}")
        self._fraud_index = classes.index(1)
        self.version = version or path.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
        logger.info("Modèle chargé : %s (version %s)", path, self.version)

    def predict(self, offer: JobOfferIn) -> Prediction:
        text = offer_text(offer)
        if self.vectorizer is not None:
            features = self.vectorizer.transform([clean_text(text)])
        else:
            features = [text]
        proba = self.model.predict_proba(features)[0]
        return Prediction(score=float(proba[self._fraud_index]))


def load_classifier(
    model_path: str | None, model_version: str | None = None, vectorizer_path: str | None = None,
) -> Classifier:
    """MODEL_PATH vide : classifieur aléatoire. Sinon le modèle ; un fichier invalide empêche le démarrage."""
    if not model_path:
        logger.warning("MODEL_PATH vide : résultats ALÉATOIRES (classifieur de démonstration)")
        return RandomClassifier()
    return SklearnClassifier(model_path, model_version, vectorizer_path or None)


def _risk_level(score: float) -> str:
    if score < 0.35:
        return "low"
    if score < 0.65:
        return "medium"
    return "high"


def classify(classifier: Classifier, offer: JobOfferIn) -> ClassificationOut:
    prediction = classifier.predict(offer)
    score = round(min(max(prediction.score, 0.0), 1.0), 2)
    fraudulent = score >= FRAUD_THRESHOLD
    return ClassificationOut(
        label="fraudulent" if fraudulent else "legit",
        score=score,
        confidence=score if fraudulent else round(1 - score, 2),
        risk_level=_risk_level(score),
        reasons=prediction.reasons,
        model_version=classifier.version,
        warning=WARNING,
    )

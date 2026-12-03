"""Classification des offres d'emploi.

Un classifieur fournit `version` et `predict(offer) -> Prediction` (probabilité de fraude).
classify() en tire la réponse complète : classe, confiance, niveau de risque, avertissement.

Implémentation PROVISOIRE : RandomClassifier tire un score au hasard, en attendant le modèle.
Pour brancher le vrai modèle : écrire une classe avec la même interface (chargée une fois
au démarrage, dans create_app) et la passer à create_app(classifier=...). Si le modèle n'est
pas chargé ou plante : lever ApiError("model_unavailable").
"""
import random
from dataclasses import dataclass, field
from typing import Protocol

from fakejob.jobs.schemas import ClassificationOut, JobOfferIn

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

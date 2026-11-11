"""Classification des offres d'emploi.

Implémentation PROVISOIRE : heuristique déterministe en attendant le modèle.
Pour brancher le vrai modèle, remplacer le corps de classify() en gardant sa
signature et ClassificationOut (voir Sprint4-Contrat-classification.md).
"""
import re
import unicodedata

from app.schemas.job import ClassificationOut, JobOfferIn

MODEL_VERSION = "heuristique-v0"

_BASE_SCORE = 0.05

_FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.fr", "hotmail.com", "hotmail.fr",
    "outlook.com", "outlook.fr", "live.com", "live.fr", "aol.com", "icloud.com",
    "gmx.com", "gmx.fr", "yandex.com", "proton.me", "protonmail.com", "mail.com",
}

# (motifs sans accents, poids, raison affichée)
_KEYWORD_SIGNALS = [
    (
        ["virement", "western union", "moneygram", "frais d'inscription", "frais de dossier",
         "paiement a l'avance", "payer pour", "bitcoin", "crypto", "carte cadeau",
         "wire transfer", "registration fee", "upfront payment", "gift card"],
        0.45,
        "L'offre demande un paiement ou un transfert d'argent.",
    ),
    (
        ["gains rapides", "argent facile", "argent rapide", "revenu garanti", "sans experience",
         "devenez riche", "earn money", "quick money", "easy money", "no experience",
         "guaranteed income", "get rich"],
        0.30,
        "L'offre promet des gains rapides ou sans expérience.",
    ),
    (
        ["whatsapp", "telegram", "signal"],
        0.25,
        "Le recrutement passe par une messagerie instantanée.",
    ),
    (
        ["urgent", "immediatement", "places limitees", "asap", "immediately", "limited spots"],
        0.10,
        "L'offre insiste sur l'urgence.",
    ),
]


def _normalize(text: str) -> str:
    # minuscules, sans accents, apostrophes unifiées
    text = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c))


def _contains(text: str, pattern: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(pattern) + r"(?!\w)", text) is not None


def _risk_level(score: float) -> str:
    if score < 0.35:
        return "low"
    if score < 0.65:
        return "medium"
    return "high"


def classify(offer: JobOfferIn) -> ClassificationOut:
    signals: list[tuple[float, str]] = []
    text = _normalize(" ".join(filter(None, [
        offer.title, offer.description, offer.requirements, offer.benefits, offer.company_profile,
    ])))

    for patterns, weight, reason in _KEYWORD_SIGNALS:
        if any(_contains(text, p) for p in patterns):
            signals.append((weight, reason))

    if offer.contact_email and offer.contact_email.split("@")[-1] in _FREE_EMAIL_DOMAINS:
        signals.append((0.35, "Le contact passe par une adresse email gratuite."))
    if not offer.company_name and not offer.company_profile:
        signals.append((0.20, "L'entreprise n'est pas identifiée."))
    if offer.has_company_logo is False:
        signals.append((0.10, "L'offre n'a pas de logo d'entreprise."))
    if len(offer.description) < 200:
        signals.append((0.15, "La description est très courte."))
    if offer.description.count("!") >= 3 or sum(w.isupper() and len(w) > 3 for w in offer.description.split()) >= 5:
        signals.append((0.10, "Le ton est très insistant (majuscules, points d'exclamation)."))
    if not offer.salary_range:
        signals.append((0.05, "Le salaire n'est pas indiqué."))

    # Combinaison « au moins un signal est vrai » : 1 - Π(1 - poids)
    remaining = 1 - _BASE_SCORE
    for weight, _ in signals:
        remaining *= 1 - weight
    score = round(1 - remaining, 2)

    # Raisons les plus fortes d'abord
    reasons = [reason for _, reason in sorted(signals, key=lambda s: -s[0])]
    return ClassificationOut(
        label="fraudulent" if score >= 0.5 else "legit",
        score=score,
        risk_level=_risk_level(score),
        reasons=reasons,
        model_version=MODEL_VERSION,
    )

"""Texte donné au modèle. Partagé avec l'entraînement (ml/train_model.py) : les deux DOIVENT être identiques.

Sinon le modèle reçoit en production un texte différent de celui qu'il a appris, et ses
prédictions ne valent plus rien, sans aucune erreur visible.
"""
import re

# Champs utilisés à l'entraînement (colonnes du dataset EMSCAD), dans l'ordre de concaténation
TEXT_FIELDS = ("title", "company_profile", "description", "requirements")


def clean_text(text: str) -> str:
    """Nettoyage du modèle tfidf-logreg : minuscules, sans HTML, ponctuation ni chiffres."""
    text = str(text).lower()
    text = re.sub(r"<[^>]*>", "", text)   # HTML
    text = re.sub(r"[^\w\s]", "", text)   # ponctuation
    text = re.sub(r"\d+", "", text)       # chiffres
    return text


def join_fields(values) -> str:
    """Champs texte joints par un espace, champs vides ignorés."""
    return " ".join(str(v) for v in values if v)


def offer_text(offer) -> str:
    """Texte brut d'une offre (JobOfferIn) : TEXT_FIELDS joints par un espace."""
    return join_fields(getattr(offer, field) for field in TEXT_FIELDS)

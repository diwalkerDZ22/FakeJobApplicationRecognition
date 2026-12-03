"""Contrat de POST /jobs/classify (voir docs/Sprint4-Contrat-classification.md et docs/Sprint5-Refonte-auth-kit.md)."""
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, HttpUrl, StringConstraints, field_validator


def _text(max_length: int, min_length: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)]


class JobOfferIn(BaseModel):
    title: _text(200, min_length=1)
    description: _text(20_000, min_length=20)
    company_name: _text(200) | None = None
    company_profile: _text(10_000) | None = None
    requirements: _text(10_000) | None = None
    benefits: _text(10_000) | None = None
    location: _text(200) | None = None
    salary_range: _text(100) | None = None
    employment_type: _text(50) | None = None
    contact_email: EmailStr | None = None
    url: HttpUrl | None = None
    telecommuting: bool | None = None
    has_company_logo: bool | None = None

    @field_validator(
        "company_name", "company_profile", "requirements", "benefits", "location",
        "salary_range", "employment_type", "contact_email", "url",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, value):
        # Un champ vide envoyé par un formulaire est traité comme absent
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("contact_email", mode="before")
    @classmethod
    def _normalize_email(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class ClassificationOut(BaseModel):
    label: Literal["legit", "fraudulent"]
    score: float = Field(ge=0.0, le=1.0, description="Probabilité que l'offre soit frauduleuse")
    confidence: float = Field(ge=0.0, le=1.0, description="Confiance dans la classe prédite (score ou 1 - score)")
    risk_level: Literal["low", "medium", "high"]
    reasons: list[str] = []
    model_version: str
    warning: str = Field(description="Avertissement à toujours afficher avec le résultat")

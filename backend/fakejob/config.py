"""Réglages de l'application (sans préfixe). Ceux d'auth-kit sont lus par AuthSettings (préfixe AUTH_)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str
    # "require" pour Supabase, "disable" pour un PostgreSQL local (ignoré en SQLite)
    DATABASE_SSLMODE: str | None = "require"
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]
    LOG_LEVEL: str = "INFO"
    # Swagger (/docs) et le schéma OpenAPI : à désactiver en production
    API_DOCS: bool = True

    # "console" (dev uniquement) : les mails sont écrits dans les logs au lieu d'être envoyés
    # "resend-console" (dev / démo) : chaque lien dans les logs ET par Resend quand il l'accepte
    EMAIL_BACKEND: str = "resend"
    RESEND_API_KEY: str = ""
    MAIL_FROM: str = "onboarding@resend.dev"
    MAIL_FROM_NAME: str = "FakeJob Detector"

    # "redis://host:6379" avec plusieurs workers ou serveurs
    RATE_LIMIT_STORAGE_URI: str = "memory://"
    PASSWORD_BREACH_CHECK: bool = True

    # Modèle d'IA scikit-learn (joblib), chemins relatifs au dossier backend/ (vide : résultats aléatoires)
    MODEL_PATH: str = ""
    # Vectoriseur TF-IDF séparé du modèle (vide : MODEL_PATH est un Pipeline complet)
    VECTORIZER_PATH: str = ""
    # Affiché dans chaque résultat (défaut : nom du fichier)
    MODEL_VERSION: str = ""

    # Analyses d'offres par minute et par IP
    CLASSIFY_RATE_LIMIT: str = "30/minute"

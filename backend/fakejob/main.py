"""Application FakeJob : auth-kit (comptes, connexion par lien email, rôles, journal) + analyse des offres.

    cd backend
    python -m uvicorn --factory fakejob.main:create_app --reload      # Swagger : http://127.0.0.1:8000/docs
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker

from auth_kit import CSRF_HEADER, AuthKit, AuthSettings
from auth_kit.adapters import ConsoleEmailSender, HibpBreachChecker, LimitsRateLimiter, ResendEmailSender
from auth_kit.db import create_engine_from_url, session_dependency

from fakejob.config import AppSettings
from fakejob.jobs.classifier import Classifier, load_classifier
from fakejob.jobs.router import build_jobs_router
from fakejob.roles import PERMISSIONS, ROLES

# Codes d'erreur propres à l'application, au format du kit {"code", "message"}
APP_ERRORS = {
    "model_unavailable": (503, "Le service d'analyse est momentanément indisponible, réessayez plus tard."),
}


def _configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    for name in ("auth_kit", "fakejob"):
        logger = logging.getLogger(name)
        logger.setLevel(level.upper())
        if not logger.handlers:
            logger.addHandler(handler)


class DemoEmailSender:
    """DEV / DÉMO UNIQUEMENT (EMAIL_BACKEND=resend-console) : chaque mail est écrit dans les logs
    du backend (lien compris) ET envoyé par Resend quand Resend l'accepte (en mode test, seulement
    l'adresse du compte Resend). L'envoi réussit si l'un des deux a marché."""

    def __init__(self, mailer, console):
        self.mailer, self.console = mailer, console

    def send(self, message) -> bool:
        logged = self.console.send(message)
        try:
            sent = bool(self.mailer.send(message))
        except Exception:
            sent = False
        if not sent:
            logging.getLogger(__name__).warning("Mail %s non envoyé par Resend : utiliser le lien ci-dessus", message.purpose)
        return sent or logged


def build_kit(app_settings: AppSettings, auth_settings: AuthSettings, get_db, email=None, rate_limiter=None) -> AuthKit:
    if email is None:
        resend = lambda: ResendEmailSender(   # noqa: E731
            app_settings.RESEND_API_KEY,
            f"{app_settings.MAIL_FROM_NAME} <{app_settings.MAIL_FROM}>",
        )
        if app_settings.EMAIL_BACKEND == "console":
            email = ConsoleEmailSender()
        elif app_settings.EMAIL_BACKEND == "resend-console":
            email = DemoEmailSender(resend(), ConsoleEmailSender())
        else:
            email = resend()
    return AuthKit(
        settings=auth_settings,
        get_db=get_db,
        email=email,
        rate_limiter=rate_limiter or LimitsRateLimiter(app_settings.RATE_LIMIT_STORAGE_URI),
        breach_checker=HibpBreachChecker() if app_settings.PASSWORD_BREACH_CHECK else None,
        permissions=PERMISSIONS,
        roles=ROLES,
        errors=APP_ERRORS,
    )


def create_app(
    env_file: str | None = ".env",
    *,
    app_settings: AppSettings | None = None,
    auth_settings: AuthSettings | None = None,
    classifier: Classifier | None = None,
    email=None,
    rate_limiter=None,
) -> FastAPI:
    """Les paramètres nommés servent aux tests (réglages, mails en mémoire, classifieur fixé)."""
    app_settings = app_settings or AppSettings(_env_file=env_file)
    auth_settings = auth_settings or AuthSettings(_env_file=env_file)
    _configure_logging(app_settings.LOG_LEVEL)

    engine = create_engine_from_url(app_settings.DATABASE_URL, sslmode=app_settings.DATABASE_SSLMODE)
    get_db = session_dependency(sessionmaker(bind=engine, autoflush=False))
    kit = build_kit(app_settings, auth_settings, get_db, email=email, rate_limiter=rate_limiter)

    docs = app_settings.API_DOCS
    app = FastAPI(
        title=auth_settings.app_name,
        description="Détection des offres d'emploi frauduleuses.",
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    # Frontend sur une autre origine que l'API : son origine dans CORS_ORIGINS, et le header CSRF
    # autorisé, sinon /auth/refresh et /auth/logout échouent au preflight.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type", CSRF_HEADER],
    )
    # error_scope="app" : les routes /jobs renvoient aussi les erreurs au format {"code", "message"}
    kit.install(app, error_scope="app")
    # Modèle chargé une seule fois, ici (pas à chaque requête)
    classifier = classifier or load_classifier(app_settings.MODEL_PATH, app_settings.MODEL_VERSION or None, app_settings.VECTORIZER_PATH)
    app.include_router(build_jobs_router(kit, classifier, app_settings.CLASSIFY_RATE_LIMIT))

    app.state.auth_kit = kit
    app.state.engine = engine
    return app

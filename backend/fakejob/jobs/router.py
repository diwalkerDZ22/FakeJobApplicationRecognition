"""Routes métier : analyse d'une offre d'emploi (permission jobs:classify)."""
import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from auth_kit import ApiError, AuthKit
from auth_kit.models import User

from fakejob.jobs.classifier import Classifier, classify
from fakejob.jobs.schemas import ClassificationOut, JobOfferIn
from fakejob.roles import CLASSIFY_PERMISSION

logger = logging.getLogger(__name__)


def build_jobs_router(kit: AuthKit, classifier: Classifier, rate_limit: str) -> APIRouter:
    router = APIRouter(prefix="/jobs", tags=["offres"])

    @router.post(
        "/classify",
        response_model=ClassificationOut,
        dependencies=[Depends(kit.rate_limit(rate_limit, name="classify"))],
    )
    def classify_job(
        request: Request,
        offer: JobOfferIn,
        user: User = Depends(kit.require_permission(CLASSIFY_PERMISSION)),
        db: Session = Depends(kit.deps.get_db),
    ):
        """Analyse une offre : classe prédite, score, confiance, avertissement."""
        try:
            result = classify(classifier, offer)
        except ApiError:
            raise
        except Exception:
            logger.exception("Le classifieur %s a échoué", classifier.version)
            raise ApiError("model_unavailable")
        logger.info("Offre analysée par %s : %s (score=%.2f, modèle=%s)",
                    user.username, result.label, result.score, result.model_version)
        # Le texte de l'offre n'est pas journalisé : seulement le résultat
        kit.record_event(
            db, "job_classified", user=user, request=request,
            details={"label": result.label, "score": result.score, "model_version": result.model_version},
        )
        return result

    return router

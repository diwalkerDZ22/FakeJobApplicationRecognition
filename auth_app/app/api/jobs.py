import logging

from fastapi import APIRouter, Depends, Request

from app.api.auth import require_permission
from app.core.limiter import limiter
from app.db.models import User
from app.schemas.job import ClassificationOut, JobOfferIn
from app.services.classifier import classify

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/jobs/classify", response_model=ClassificationOut)
@limiter.limit("30/minute")
def classify_job(
    request: Request,
    offer: JobOfferIn,
    user: User = Depends(require_permission("jobs:classify")),
):
    result = classify(offer)
    logger.info(
        "Classification par %s : %s (score=%.2f, modèle=%s)",
        user.username, result.label, result.score, result.model_version,
    )
    return result

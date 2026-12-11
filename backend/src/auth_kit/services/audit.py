"""Journal de sécurité : enregistrement et consultation des événements.

    record(db, ctx, "login_failed", user=user, client=client, level="warning")

Les services du kit l'appellent après leur propre commit ; le projet passe par kit.record_event().
Un échec d'écriture du journal est loggé mais ne fait jamais échouer la requête.
Jamais d'email, de mot de passe ni de token dans details.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from auth_kit.context import KitContext
from auth_kit.models import SecurityEvent, User

if TYPE_CHECKING:   # sessions importe ce module : pas d'import circulaire à l'exécution
    from auth_kit.services.sessions import ClientInfo

logger = logging.getLogger(__name__)

LEVELS = ("info", "warning", "critical")

# Événements enregistrés par le kit (le projet peut en ajouter d'autres, préfixés de préférence)
KIT_EVENTS: dict[str, str] = {
    "register": "info",
    "register_existing_email": "info",
    "email_verified": "info",
    "login_failed": "warning",
    "login_refused": "warning",
    "login_blocked": "warning",
    "login_link_sent": "info",
    "login_success": "info",
    "login_denied": "critical",
    "logout": "info",
    "refresh_reuse": "critical",
    "password_reset_requested": "info",
    "password_reset": "info",
    "password_changed": "info",
    "password_change_failed": "warning",
    "session_revoked": "info",
    "sessions_revoked": "info",
    "user_updated": "warning",
    "permission_denied": "warning",
    "rate_limited": "warning",
}

_MAX_EVENT_LENGTH = 64


def record(
    db: Session,
    ctx: KitContext,
    event: str,
    *,
    user: User | None = None,
    user_id: int | None = None,
    actor: User | None = None,
    client: "ClientInfo | None" = None,
    level: str | None = None,
    details: dict | None = None,
) -> SecurityEvent | None:
    """Ajoute un événement et le commit. None si le journal est désactivé ou si l'écriture échoue.

    À appeler quand l'état de l'appelant est déjà commité : en cas d'erreur, la session est
    annulée (rollback) pour rester utilisable.
    """
    if not ctx.audit:
        return None
    level = level or KIT_EVENTS.get(event, "info")
    if level not in LEVELS:
        raise ValueError(f"Niveau inconnu : {level!r} (attendu : {', '.join(LEVELS)})")
    if not event or len(event) > _MAX_EVENT_LENGTH:
        raise ValueError(f"Nom d'événement vide ou trop long (max {_MAX_EVENT_LENGTH})")

    ip = client.ip[:64] if client and client.ip else None
    user_agent = client.user_agent[:255] if client and client.user_agent else None
    row = SecurityEvent(
        created_at=datetime.now(timezone.utc),
        event=event,
        level=level,
        user_id=user.id if user is not None else user_id,
        actor_id=actor.id if actor is not None else None,
        ip=ip,
        user_agent=user_agent,
        details=details or None,
    )
    try:
        db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Événement %r non enregistré dans le journal de sécurité", event)
        return None
    return row


def list_events(
    db: Session,
    *,
    event: str | None = None,
    level: str | None = None,
    user_id: int | None = None,
    since: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[SecurityEvent], int]:
    """Événements les plus récents d'abord, filtrés."""
    query = db.query(SecurityEvent)
    if event:
        query = query.filter(SecurityEvent.event == event)
    if level:
        query = query.filter(SecurityEvent.level == level)
    if user_id is not None:
        query = query.filter(SecurityEvent.user_id == user_id)
    if since is not None:
        query = query.filter(SecurityEvent.created_at >= since)
    total = query.count()
    rows = (
        query.order_by(SecurityEvent.created_at.desc(), SecurityEvent.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return rows, total


def cleanup(db: Session, keep_days: int, now: datetime | None = None) -> int:
    """Supprime les événements plus vieux que keep_days. Renvoie le nombre supprimé."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=keep_days)
    deleted = db.query(SecurityEvent).filter(SecurityEvent.created_at < cutoff).delete(synchronize_session=False)
    db.commit()
    return deleted

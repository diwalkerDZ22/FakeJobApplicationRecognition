"""Administration : utilisateurs (fonctionnalité "admin", permission users:manage) et
journal de sécurité (fonctionnalité "audit", permission security:read)."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from auth_kit.context import ADMIN_PERMISSION, AUDIT_PERMISSION, KitContext
from auth_kit.http.deps import AuthDependencies, client_info
from auth_kit.http.schemas import (
    AdminUserList, AdminUserOut, AdminUserUpdate, RoleOut, SecurityEventList, SecurityEventOut,
)
from auth_kit.models import User
from auth_kit.services import admin as service, audit


def build_admin_router(ctx: KitContext, deps: AuthDependencies) -> APIRouter:
    router = APIRouter(tags=["admin"])
    admin_only = deps.require_permission(ADMIN_PERMISSION)

    @router.get("/users", response_model=AdminUserList)
    def list_users(
        search: str | None = Query(default=None, max_length=100),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        admin: User = Depends(admin_only),
        db: Session = Depends(deps.get_db),
    ):
        users, total = service.list_users(db, search, limit, offset)
        return AdminUserList(items=[AdminUserOut.from_user(u) for u in users], total=total, limit=limit, offset=offset)

    @router.get("/users/{user_id}", response_model=AdminUserOut)
    def get_user(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(deps.get_db)):
        return AdminUserOut.from_user(service.get_user_or_404(db, user_id))

    @router.patch("/users/{user_id}", response_model=AdminUserOut)
    def update_user(
        request: Request,
        user_id: int,
        payload: AdminUserUpdate,
        admin: User = Depends(admin_only),
        db: Session = Depends(deps.get_db),
    ):
        updated = service.update_user(db, ctx, admin, user_id, payload.role, payload.disabled, client_info(request))
        return AdminUserOut.from_user(updated)

    @router.get("/roles", response_model=list[RoleOut])
    def list_roles(admin: User = Depends(admin_only), db: Session = Depends(deps.get_db)):
        return [
            RoleOut(name=r.name, description=r.description, permissions=sorted(p.code for p in r.permissions))
            for r in service.list_roles(db)
        ]

    return router


def build_audit_router(ctx: KitContext, deps: AuthDependencies) -> APIRouter:
    router = APIRouter(tags=["admin"])
    auditor = deps.require_permission(AUDIT_PERMISSION)

    @router.get("/security-events", response_model=SecurityEventList)
    def list_security_events(
        event: str | None = Query(default=None, max_length=64),
        level: Literal["info", "warning", "critical"] | None = None,
        user_id: int | None = Query(default=None, ge=1),
        since: datetime | None = None,
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
        admin: User = Depends(auditor),
        db: Session = Depends(deps.get_db),
    ):
        """Journal de sécurité, du plus récent au plus ancien."""
        rows, total = audit.list_events(
            db, event=event, level=level, user_id=user_id, since=since, limit=limit, offset=offset,
        )
        return SecurityEventList(
            items=[SecurityEventOut.from_event(r) for r in rows], total=total, limit=limit, offset=offset,
        )

    return router

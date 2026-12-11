"""journal de sécurité (table security_events)

Revision ID: 9b1f3c7d5e21
Revises: 7c4e1a9b2f30
Create Date: 2026-11-29 10:00:00.000000

La permission security:read est créée par seed_roles (auth-kit seed-roles ou kit.seed_roles(db)).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9b1f3c7d5e21'
down_revision: Union[str, Sequence[str], None] = '7c4e1a9b2f30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "security_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("event", sa.String(64), nullable=False),
        sa.Column("level", sa.String(16), nullable=False, server_default="info"),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("ip", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.CheckConstraint("level IN ('info', 'warning', 'critical')", name="ck_security_events_level"),
    )
    op.create_index("ix_security_events_created_at", "security_events", ["created_at"])
    op.create_index("ix_security_events_event", "security_events", ["event"])
    op.create_index("ix_security_events_user_id", "security_events", ["user_id"])

    # Supabase : empêche l'accès via l'API REST publique (PostgreSQL uniquement)
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE security_events ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("security_events")   # supprime aussi ses index

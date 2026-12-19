"""add organization_creator_bans table

Revision ID: 0004_org_creator_bans
Revises: 0003_bio_verification
Create Date: 2026-12-19 14:15:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.db.base

revision: str = "0004_org_creator_bans"
down_revision: str | None = "0003_bio_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "organization_creator_bans",
        sa.Column("organization_id", app.db.base.GUID(), nullable=False),
        sa.Column("creator_user_id", app.db.base.GUID(), nullable=False),
        sa.Column("banned_by", app.db.base.GUID(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", app.db.base.GUID(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_organization_creator_bans_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["creator_user_id"],
            ["users.id"],
            name=op.f("fk_organization_creator_bans_creator_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["banned_by"],
            ["users.id"],
            name=op.f("fk_organization_creator_bans_banned_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organization_creator_bans")),
        sa.UniqueConstraint(
            "organization_id",
            "creator_user_id",
            name="org_creator_ban",
        ),
    )
    op.create_index(
        "ix_organization_creator_bans_organization_id",
        "organization_creator_bans",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_organization_creator_bans_creator_user_id",
        "organization_creator_bans",
        ["creator_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_organization_creator_bans_creator_user_id",
        table_name="organization_creator_bans",
    )
    op.drop_index(
        "ix_organization_creator_bans_organization_id",
        table_name="organization_creator_bans",
    )
    op.drop_table("organization_creator_bans")

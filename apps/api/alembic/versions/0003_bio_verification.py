"""add bio verification and submission ownership columns

Revision ID: 0003_bio_verification
Revises: 0002_auth_tokens
Create Date: 2026-12-19 14:10:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_bio_verification"
down_revision: str | None = "0002_auth_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("social_accounts") as batch_op:
        batch_op.add_column(sa.Column("bio_verification_code", sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column(
                "bio_verification_status",
                sa.String(length=32),
                nullable=False,
                server_default="pending_bio",
            )
        )
        batch_op.add_column(
            sa.Column("bio_verified_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("bio_verified_method", sa.String(length=32), nullable=True))
        batch_op.create_unique_constraint(
            "uq_social_accounts_bio_verification_code", ["bio_verification_code"]
        )

    with op.batch_alter_table("video_submissions") as batch_op:
        batch_op.add_column(sa.Column("owner_channel_id", sa.String(length=160), nullable=True))
        batch_op.add_column(
            sa.Column(
                "ownership_status",
                sa.String(length=32),
                nullable=False,
                server_default="unchecked",
            )
        )
        batch_op.add_column(
            sa.Column("last_stats_sync_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("last_stats_sync_status", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("video_submissions") as batch_op:
        batch_op.drop_column("last_stats_sync_status")
        batch_op.drop_column("last_stats_sync_at")
        batch_op.drop_column("ownership_status")
        batch_op.drop_column("owner_channel_id")

    with op.batch_alter_table("social_accounts") as batch_op:
        batch_op.drop_constraint("uq_social_accounts_bio_verification_code", type_="unique")
        batch_op.drop_column("bio_verified_method")
        batch_op.drop_column("bio_verified_at")
        batch_op.drop_column("bio_verification_status")
        batch_op.drop_column("bio_verification_code")

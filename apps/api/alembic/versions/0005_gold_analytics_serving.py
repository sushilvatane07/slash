"""add gold analytics serving and authenticity tables

Revision ID: 0005_gold_analytics_serving
Revises: 0004_org_creator_bans
Create Date: 2026-12-20 22:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.db.base
import app.db.types

revision: str = "0005_gold_analytics_serving"
down_revision: str | None = "0004_org_creator_bans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "gold_submission_authenticity",
        sa.Column("submission_id", app.db.base.GUID(), nullable=False),
        sa.Column("data_mode", sa.String(length=16), nullable=False),
        sa.Column("campaign_id", app.db.base.GUID(), nullable=False),
        sa.Column("organization_id", app.db.base.GUID(), nullable=False),
        sa.Column("creator_user_id", app.db.base.GUID(), nullable=False),
        sa.Column("platform", sa.String(length=24), nullable=False),
        sa.Column("latest_views", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_likes", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_comments", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_shares", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("engagement_rate_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("views_growth_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("check_submission_approved", sa.Boolean(), nullable=False),
        sa.Column("check_ownership_verified", sa.Boolean(), nullable=False),
        sa.Column("check_trusted_metric_source", sa.Boolean(), nullable=False),
        sa.Column("check_account_and_campaign_clean", sa.Boolean(), nullable=False),
        sa.Column("check_anomaly_clear", sa.Boolean(), nullable=False),
        sa.Column("authenticity_status", sa.String(length=32), nullable=False),
        sa.Column("hold_reasons", app.db.types.JSONPayload(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("gross_estimated_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("eligible_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("verification_source", sa.String(length=48), nullable=False),
        sa.Column("snapshot_freshness_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", app.db.base.GUID(), nullable=False),
        sa.CheckConstraint("data_mode IN ('prod', 'demo')", name=op.f("ck_gold_submission_authenticity_gold_sub_auth_mode_valid")),
        sa.CheckConstraint(
            "authenticity_status IN ('eligible', 'pending_verification', 'on_hold')",
            name=op.f("ck_gold_submission_authenticity_gold_sub_auth_status_valid"),
        ),
        sa.CheckConstraint(
            "platform IN ('youtube', 'instagram', 'tiktok')",
            name=op.f("ck_gold_submission_authenticity_gold_sub_auth_platform_valid"),
        ),
        sa.CheckConstraint(
            "gross_estimated_amount IS NULL OR gross_estimated_amount >= 0",
            name=op.f("ck_gold_submission_authenticity_gold_sub_auth_gross_non_neg"),
        ),
        sa.CheckConstraint(
            "eligible_amount IS NULL OR eligible_amount >= 0",
            name=op.f("ck_gold_submission_authenticity_gold_sub_auth_eligible_non_neg"),
        ),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["creator_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submission_id"], ["video_submissions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_submission_authenticity")),
        sa.UniqueConstraint("submission_id", "data_mode", name="uq_gold_sub_auth_sub_mode"),
    )
    op.create_index("ix_gold_submission_authenticity_campaign_id", "gold_submission_authenticity", ["campaign_id"])
    op.create_index("ix_gold_sub_auth_creator_mode", "gold_submission_authenticity", ["creator_user_id", "data_mode"])
    op.create_index("ix_gold_sub_auth_org_mode", "gold_submission_authenticity", ["organization_id", "data_mode"])
    op.create_index("ix_gold_sub_auth_status_mode", "gold_submission_authenticity", ["authenticity_status", "data_mode"])

    op.create_table(
        "gold_creator_earnings_summary",
        sa.Column("creator_user_id", app.db.base.GUID(), nullable=False),
        sa.Column("data_mode", sa.String(length=16), nullable=False),
        sa.Column("total_submissions", sa.Integer(), nullable=False),
        sa.Column("approved_submissions", sa.Integer(), nullable=False),
        sa.Column("eligible_submissions", sa.Integer(), nullable=False),
        sa.Column("pending_submissions", sa.Integer(), nullable=False),
        sa.Column("on_hold_submissions", sa.Integer(), nullable=False),
        sa.Column("latest_views", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_likes", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_comments", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_shares", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("estimated_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("on_hold_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("eligible_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("snapshot_freshness_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", app.db.base.GUID(), nullable=False),
        sa.CheckConstraint("data_mode IN ('prod', 'demo')", name=op.f("ck_gold_creator_earnings_summary_gold_creator_mode_valid")),
        sa.ForeignKeyConstraint(["creator_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_creator_earnings_summary")),
        sa.UniqueConstraint("creator_user_id", "data_mode", name="uq_gold_creator_mode"),
    )
    op.create_index("ix_gold_creator_earnings_summary_creator_user_id", "gold_creator_earnings_summary", ["creator_user_id"])

    op.create_table(
        "gold_agency_performance_summary",
        sa.Column("organization_id", app.db.base.GUID(), nullable=False),
        sa.Column("data_mode", sa.String(length=16), nullable=False),
        sa.Column("total_campaigns", sa.Integer(), nullable=False),
        sa.Column("total_submissions", sa.Integer(), nullable=False),
        sa.Column("approved_submissions", sa.Integer(), nullable=False),
        sa.Column("eligible_submissions", sa.Integer(), nullable=False),
        sa.Column("pending_submissions", sa.Integer(), nullable=False),
        sa.Column("on_hold_submissions", sa.Integer(), nullable=False),
        sa.Column("latest_views", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_likes", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_comments", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_shares", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("engagement_rate_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("estimated_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("on_hold_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("eligible_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("snapshot_freshness_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", app.db.base.GUID(), nullable=False),
        sa.CheckConstraint("data_mode IN ('prod', 'demo')", name=op.f("ck_gold_agency_performance_summary_gold_agency_mode_valid")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_agency_performance_summary")),
        sa.UniqueConstraint("organization_id", "data_mode", name="uq_gold_agency_mode"),
    )
    op.create_index("ix_gold_agency_performance_summary_organization_id", "gold_agency_performance_summary", ["organization_id"])

    op.create_table(
        "gold_platform_overview_summary",
        sa.Column("data_mode", sa.String(length=16), nullable=False),
        sa.Column("tracked_campaigns", sa.Integer(), nullable=False),
        sa.Column("tracked_submissions", sa.Integer(), nullable=False),
        sa.Column("approved_submissions", sa.Integer(), nullable=False),
        sa.Column("eligible_submissions", sa.Integer(), nullable=False),
        sa.Column("pending_submissions", sa.Integer(), nullable=False),
        sa.Column("on_hold_submissions", sa.Integer(), nullable=False),
        sa.Column("latest_views", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_likes", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_comments", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("latest_shares", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("estimated_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("on_hold_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("eligible_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("snapshot_freshness_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", app.db.base.GUID(), nullable=False),
        sa.CheckConstraint("data_mode IN ('prod', 'demo')", name=op.f("ck_gold_platform_overview_summary_gold_platform_mode_valid")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_platform_overview_summary")),
        sa.UniqueConstraint("data_mode", name="uq_gold_platform_mode"),
    )


def downgrade() -> None:
    op.drop_table("gold_platform_overview_summary")
    op.drop_index("ix_gold_agency_performance_summary_organization_id", table_name="gold_agency_performance_summary")
    op.drop_table("gold_agency_performance_summary")
    op.drop_index("ix_gold_creator_earnings_summary_creator_user_id", table_name="gold_creator_earnings_summary")
    op.drop_table("gold_creator_earnings_summary")
    op.drop_index("ix_gold_sub_auth_status_mode", table_name="gold_submission_authenticity")
    op.drop_index("ix_gold_sub_auth_org_mode", table_name="gold_submission_authenticity")
    op.drop_index("ix_gold_sub_auth_creator_mode", table_name="gold_submission_authenticity")
    op.drop_index("ix_gold_submission_authenticity_campaign_id", table_name="gold_submission_authenticity")
    op.drop_table("gold_submission_authenticity")

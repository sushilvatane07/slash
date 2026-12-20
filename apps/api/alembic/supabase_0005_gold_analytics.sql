-- SLASH Migration 0005: Gold Analytics Serving & Authenticity Tables (Supabase PostgreSQL)
-- Safe to run once after 0004_org_creator_bans.

BEGIN;

CREATE TABLE IF NOT EXISTS public.gold_submission_authenticity (
    id uuid PRIMARY KEY,
    submission_id uuid NOT NULL REFERENCES public.video_submissions(id) ON DELETE CASCADE,
    data_mode varchar(16) NOT NULL CHECK (data_mode IN ('prod', 'demo')),
    campaign_id uuid NOT NULL REFERENCES public.campaigns(id) ON DELETE CASCADE,
    organization_id uuid NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    creator_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    platform varchar(24) NOT NULL CHECK (platform IN ('youtube', 'instagram', 'tiktok')),
    latest_views numeric(18, 4),
    latest_likes numeric(18, 4),
    latest_comments numeric(18, 4),
    latest_shares numeric(18, 4),
    engagement_rate_pct numeric(10, 4),
    views_growth_pct numeric(12, 4),
    check_submission_approved boolean NOT NULL,
    check_ownership_verified boolean NOT NULL,
    check_trusted_metric_source boolean NOT NULL,
    check_account_and_campaign_clean boolean NOT NULL,
    check_anomaly_clear boolean NOT NULL,
    authenticity_status varchar(32) NOT NULL CHECK (authenticity_status IN ('eligible', 'pending_verification', 'on_hold')),
    hold_reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
    currency varchar(8) NOT NULL DEFAULT 'USD',
    gross_estimated_amount numeric(14, 2) CHECK (gross_estimated_amount IS NULL OR gross_estimated_amount >= 0),
    eligible_amount numeric(14, 2) CHECK (eligible_amount IS NULL OR eligible_amount >= 0),
    verification_source varchar(48) NOT NULL,
    snapshot_freshness_at timestamptz,
    calculated_at timestamptz NOT NULL,
    CONSTRAINT uq_gold_sub_auth_sub_mode UNIQUE (submission_id, data_mode)
);
CREATE INDEX IF NOT EXISTS ix_gold_submission_authenticity_campaign_id ON public.gold_submission_authenticity (campaign_id);
CREATE INDEX IF NOT EXISTS ix_gold_sub_auth_creator_mode ON public.gold_submission_authenticity (creator_user_id, data_mode);
CREATE INDEX IF NOT EXISTS ix_gold_sub_auth_org_mode ON public.gold_submission_authenticity (organization_id, data_mode);
CREATE INDEX IF NOT EXISTS ix_gold_sub_auth_status_mode ON public.gold_submission_authenticity (authenticity_status, data_mode);

CREATE TABLE IF NOT EXISTS public.gold_creator_earnings_summary (
    id uuid PRIMARY KEY,
    creator_user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    data_mode varchar(16) NOT NULL CHECK (data_mode IN ('prod', 'demo')),
    total_submissions integer NOT NULL DEFAULT 0,
    approved_submissions integer NOT NULL DEFAULT 0,
    eligible_submissions integer NOT NULL DEFAULT 0,
    pending_submissions integer NOT NULL DEFAULT 0,
    on_hold_submissions integer NOT NULL DEFAULT 0,
    latest_views numeric(18, 4),
    latest_likes numeric(18, 4),
    latest_comments numeric(18, 4),
    latest_shares numeric(18, 4),
    currency varchar(8) NOT NULL DEFAULT 'USD',
    estimated_amount numeric(14, 2),
    on_hold_amount numeric(14, 2),
    eligible_amount numeric(14, 2),
    snapshot_freshness_at timestamptz,
    calculated_at timestamptz NOT NULL,
    CONSTRAINT uq_gold_creator_mode UNIQUE (creator_user_id, data_mode)
);
CREATE INDEX IF NOT EXISTS ix_gold_creator_earnings_summary_creator_user_id ON public.gold_creator_earnings_summary (creator_user_id);

CREATE TABLE IF NOT EXISTS public.gold_agency_performance_summary (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    data_mode varchar(16) NOT NULL CHECK (data_mode IN ('prod', 'demo')),
    total_campaigns integer NOT NULL DEFAULT 0,
    total_submissions integer NOT NULL DEFAULT 0,
    approved_submissions integer NOT NULL DEFAULT 0,
    eligible_submissions integer NOT NULL DEFAULT 0,
    pending_submissions integer NOT NULL DEFAULT 0,
    on_hold_submissions integer NOT NULL DEFAULT 0,
    latest_views numeric(18, 4),
    latest_likes numeric(18, 4),
    latest_comments numeric(18, 4),
    latest_shares numeric(18, 4),
    engagement_rate_pct numeric(10, 4),
    currency varchar(8) NOT NULL DEFAULT 'USD',
    estimated_amount numeric(14, 2),
    on_hold_amount numeric(14, 2),
    eligible_amount numeric(14, 2),
    snapshot_freshness_at timestamptz,
    calculated_at timestamptz NOT NULL,
    CONSTRAINT uq_gold_agency_mode UNIQUE (organization_id, data_mode)
);
CREATE INDEX IF NOT EXISTS ix_gold_agency_performance_summary_organization_id ON public.gold_agency_performance_summary (organization_id);

CREATE TABLE IF NOT EXISTS public.gold_platform_overview_summary (
    id uuid PRIMARY KEY,
    data_mode varchar(16) NOT NULL CHECK (data_mode IN ('prod', 'demo')),
    tracked_campaigns integer NOT NULL DEFAULT 0,
    tracked_submissions integer NOT NULL DEFAULT 0,
    approved_submissions integer NOT NULL DEFAULT 0,
    eligible_submissions integer NOT NULL DEFAULT 0,
    pending_submissions integer NOT NULL DEFAULT 0,
    on_hold_submissions integer NOT NULL DEFAULT 0,
    latest_views numeric(18, 4),
    latest_likes numeric(18, 4),
    latest_comments numeric(18, 4),
    latest_shares numeric(18, 4),
    currency varchar(8) NOT NULL DEFAULT 'USD',
    estimated_amount numeric(14, 2),
    on_hold_amount numeric(14, 2),
    eligible_amount numeric(14, 2),
    snapshot_freshness_at timestamptz,
    calculated_at timestamptz NOT NULL,
    CONSTRAINT uq_gold_platform_mode UNIQUE (data_mode)
);

-- Enable RLS on the new tables (consistent with rest of Supabase schema)
ALTER TABLE public.gold_submission_authenticity ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.gold_creator_earnings_summary ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.gold_agency_performance_summary ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.gold_platform_overview_summary ENABLE ROW LEVEL SECURITY;

-- Allow Fabric read-only role to inspect Gold sync tables if needed
GRANT SELECT ON public.gold_submission_authenticity,
                public.gold_creator_earnings_summary,
                public.gold_agency_performance_summary,
                public.gold_platform_overview_summary
TO slash_fabric_reader;

UPDATE public.alembic_version SET version_num = '0005_gold_analytics_serving'
WHERE version_num = '0004_org_creator_bans';

COMMIT;

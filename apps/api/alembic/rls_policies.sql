-- PostgreSQL Row-Level Security (RLS) reference policy set for SLASH.
-- Apply via Alembic migration when running on PostgreSQL / Supabase.
-- FastAPI sets transaction-local settings before executing queries:
--   SET LOCAL app.current_user_id = '<uuid>';
--   SET LOCAL app.current_user_role = '<creator|agency|admin>';
--   SET LOCAL app.current_org_ids = '<uuid1,uuid2>';
--
-- Backend service-role connections must remain strictly server-side.

ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE creator_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE social_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE api_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE campaigns ENABLE ROW LEVEL SECURITY;
ALTER TABLE campaign_applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE campaign_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE video_submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE submission_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE submission_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;

-- Example helper predicates using current_setting(..., true)
CREATE OR REPLACE FUNCTION slash_is_admin() RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT current_setting('app.current_user_role', true) = 'admin';
$$;

CREATE OR REPLACE FUNCTION slash_current_user_id() RETURNS uuid LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.current_user_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION slash_in_org(target_org uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT slash_is_admin() OR target_org = ANY(
    string_to_array(NULLIF(current_setting('app.current_org_ids', true), ''), ',')::uuid[]
  );
$$;

-- Creator private data isolation
CREATE POLICY creator_profiles_owner_or_admin ON creator_profiles
  USING (user_id = slash_current_user_id() OR slash_is_admin());

CREATE POLICY social_accounts_owner_or_admin ON social_accounts
  USING (creator_user_id = slash_current_user_id() OR slash_is_admin());

CREATE POLICY notifications_owner_or_admin ON notifications
  USING (recipient_user_id = slash_current_user_id() OR slash_is_admin());

-- Encrypted credentials strictly restricted to server-side admin/system context
CREATE POLICY api_connections_admin_only ON api_connections
  USING (slash_is_admin());

-- Organization isolation
CREATE POLICY organizations_member_or_admin ON organizations
  USING (slash_in_org(id) OR verification_status = 'verified');

CREATE POLICY campaigns_public_or_org_member ON campaigns
  USING (status IN ('published', 'active', 'completed') OR slash_in_org(organization_id));

CREATE POLICY applications_creator_or_org_member ON campaign_applications
  USING (creator_user_id = slash_current_user_id() OR slash_in_org(organization_id));

CREATE POLICY campaign_members_creator_or_org_member ON campaign_members
  USING (creator_user_id = slash_current_user_id() OR slash_in_org(organization_id));

CREATE POLICY submissions_creator_or_org_member ON video_submissions
  USING (creator_user_id = slash_current_user_id() OR slash_in_org(organization_id));

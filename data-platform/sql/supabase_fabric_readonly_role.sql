-- Least-privilege read-only PostgreSQL role for Microsoft Fabric Data Factory.
-- Run this in the Supabase SQL Editor AFTER running Alembic migrations.
-- Replace REPLACE_WITH_STRONG_PASSWORD before executing.
--
-- Security guarantees:
--   - SELECT only (Fabric cannot modify operational campaigns or users)
--   - No access to users, auth_tokens, api_connections, or email/PII tables

CREATE ROLE slash_fabric_reader WITH LOGIN PASSWORD 'REPLACE_WITH_STRONG_PASSWORD';

GRANT USAGE ON SCHEMA public TO slash_fabric_reader;

GRANT SELECT ON TABLE
  public.outbox_events,
  public.campaigns,
  public.video_submissions,
  public.video_metric_snapshots
TO slash_fabric_reader;

REVOKE ALL ON TABLE
  public.users,
  public.auth_tokens,
  public.api_connections,
  public.audit_logs,
  public.notifications
FROM slash_fabric_reader;

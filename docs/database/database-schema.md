# Database Schema

All tables use `UUID` primary keys, `TIMESTAMPTZ` UTC timestamps, explicit foreign keys, check constraints, and Alembic migrations. Missing numeric metrics stay `NULL`.

## Core Tables

| Table | Purpose | Key Constraints |
|---|---|---|
| `users` | Application user mapped to Auth identity | `email` unique, `role` check (`creator`, `agency`, `admin`), `status` check |
| `organizations` | Marketing agencies | `slug` unique, `verification_status` check (`pending`, `verified`, `rejected`, `suspended`) |
| `organization_memberships` | User-to-agency membership | Unique `(organization_id, user_id)`, `member_role` check (`owner`, `member`) |
| `creator_profiles` | Creator public/profile fields | Unique `user_id` |
| `social_accounts` | Authorized external social accounts | Unique `(platform, platform_account_id)` |
| `api_connections` | Encrypted OAuth credentials (server-only) | Never returned in API responses or analytics exports |
| `campaigns` | Campaign definitions and lifecycle | `slug` unique, `max_creator_slots > 0`, date ordering checks, `compensation_type` & `status` checks |
| `campaign_applications` | Creator applications | Unique `(campaign_id, creator_user_id)`, status check |
| `campaign_members` | Accepted participation records | Unique `application_id`, created transactionally on acceptance |
| `video_submissions` | Video URL submission header | Links to `campaign_member_id`, tracks `current_version_number` and `status` |
| `submission_versions` | Immutable submitted URL revisions | Unique `(submission_id, version_number)`, `version_number >= 1` |
| `submission_reviews` | Immutable agency review decisions | Records `previous_status`, `new_status`, reviewer, timestamp, comment |
| `video_metric_snapshots` | Append-only metric observations | Unique `ingestion_key`, nullable `metric_value`, verification & source metadata |
| `growth_index_snapshots` | Explainable Growth Index records | Nullable `score` when inputs insufficient, stores `algorithm_version` & inputs |
| `notifications` | In-app and email notifications | Unique `deduplication_key`, delivery state & retry metadata |
| `audit_logs` | Immutable security & workflow audit trail | Scrubbed of secrets and tokens |
| `outbox_events` | Transactional event queue for Fabric | Unique `event_id`, retry backoff fields |
| `abuse_reports` | Admin moderation reports | Status tracking & resolution metadata |
| `data_requests` | Privacy access / deletion requests | Request type (`access`, `deletion`), status tracking |

## Tenant Isolation

- Agency operational data is keyed by `organization_id`.
- Creator private data is keyed by `creator_user_id` / `user_id`.
- PostgreSQL Row-Level Security (RLS) policies are included in the Alembic PostgreSQL migration script alongside FastAPI permission checks.

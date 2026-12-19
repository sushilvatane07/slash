# SLASH Architecture

## System Overview

SLASH is organized as a modular monorepo with strict separation between operational workflows and analytical processing:

- `apps/web`: Next.js App Router frontend using TypeScript (strict mode) and Tailwind CSS with custom neutral design tokens.
- `apps/api`: FastAPI REST API (versioned under `/api/v1`) using Pydantic v2, SQLAlchemy 2, and Alembic migrations.
- `apps/worker`: Celery worker backed by Redis for asynchronous notifications, scheduled social metric ingestion, deadline reminders, and outbox analytics export.
- `PostgreSQL`: Operational source of truth (Supabase-managed PostgreSQL in deployment) for identity mapping, organization/creator data, campaigns, applications, submissions, historical metric snapshots, audit logs, and outbox events.
- `Microsoft Fabric`: Downstream analytical platform (`SLASH_DE` / `SLASH_Lakehouse`) receiving idempotent, PII-minimized events from the PostgreSQL outbox for Bronze, Silver, and Gold transformations.

## Key Architectural Principles

1. **Server-side authorization and tenant isolation**: Every private route and API endpoint verifies identity from signed tokens and derives role and organization membership from PostgreSQL. Browser-supplied role values are never trusted.
2. **PostgreSQL RLS + service-layer guards**: Organization-scoped and creator-scoped tables include Row-Level Security policies alongside explicit FastAPI permission dependencies.
3. **Transactional outbox**: Domain mutations write an `outbox_events` row in the same database transaction as the business state change. If Fabric is offline, operational SLASH workflows continue unaffected.
4. **Honest metrics and provenance**: Missing social metrics are stored as `NULL` and displayed as unavailable. Provider adapters are independently gated by real OAuth credentials and permissions. Arbitrary submitted URLs are never fetched server-side.
5. **Immutable history**: Submission versions, review decisions, metric snapshots, and audit logs are append-only.
6. **Zero unnecessary microservices**: All operational API domains live inside one structured FastAPI application with clear boundaries (`routers`, `schemas`, `models`, `repositories`, `services`, `permissions`, `integrations`).

## Layering Inside `apps/api`

```text
HTTP Request -> Router (validation, OpenAPI) -> Permission Guard (RBAC, ownership)
             -> Service (business rules, DB transaction, audit log, outbox event)
             -> Repository (tenant-scoped SQLAlchemy queries) -> PostgreSQL
```

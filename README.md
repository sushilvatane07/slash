# SLASH

Creator campaign management and social media intelligence platform.

## Modules

1. **SLASH Campaigns**: public campaign discovery, verified agency campaign management, creator applications, participation tracking, and versioned video URL submissions.
2. **SLASH Intelligence**: provider-adapted authorized metrics ingestion, append-only historical snapshots, transparent Growth Index calculations, and Microsoft Fabric Bronze/Silver/Gold analytics export via transactional outbox.

## Monorepo Layout

- `apps/web`: Next.js App Router frontend (React, TypeScript strict, Tailwind CSS, custom accessible UI kit)
- `apps/api`: FastAPI backend (Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL)
- `apps/worker`: Celery background worker (notifications, scheduled metric ingestion, outbox export)
- `packages/shared-types`: Shared enums, status definitions, and TypeScript contract types
- `infrastructure/docker`: Dockerfiles and `docker-compose.yml` for PostgreSQL, Redis, API, worker, and web
- `data-platform`: Production-aligned Microsoft Fabric contracts and PySpark notebooks (decoupled from legacy prototype tables)
- `docs`: Architecture, database schema, role-permission matrix, API contracts, security, and runbooks
- `tests`: End-to-end acceptance test plans and suites

## Quick Start (Local)

Copy `.env.example` to `.env` and populate required local values. Do not commit `.env`.

### With Docker Compose

```bash
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

### Without Docker

See [docs/runbooks/local-development.md](docs/runbooks/local-development.md).

## Current Implementation Status

- Phase 0 (Audit): Completed.
- Phase 1 (Foundation): In progress.
- External credentials, legal policy approvals, custom domain, TLS, and owner-supplied brand assets remain mandatory production launch blockers. See [docs/runbooks/launch-checklist.md](docs/runbooks/launch-checklist.md).

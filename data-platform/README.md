# SLASH Data Platform (Microsoft Fabric)

Operational authentication, campaigns, applications, and submissions remain strictly in PostgreSQL.

This directory contains production-aligned analytics contracts and PySpark notebook definitions targeting:

- Workspace: `SLASH_DE`
- Lakehouse: `SLASH_Lakehouse`
- Bronze, Silver, and Gold medallion layers

## Legacy Prototype Notice

Existing prototype tables (`NB_01_Data_Ingestion`, `PL_SLASH_Main_Pipeline`) contain earlier category-to-campaign mappings and synthetic video records. They are **not** production data and must not be mixed into production reporting.

All production-aligned tables introduced in Phase 9 will use versioned, PII-minimized contracts populated solely through PostgreSQL transactional `outbox_events` with idempotent `event_id` deduplication.

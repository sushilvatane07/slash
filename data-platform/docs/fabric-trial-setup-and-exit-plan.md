# SLASH Data Engineering: Fabric Trial Setup and Zero-Lock-In Exit Plan

This guide sets up SLASH Intelligence on your activated **Microsoft Fabric Trial** (`SLASH_DE` / `SLASH_Lakehouse`) while keeping 100% open storage and portable transformation code so you can leave Fabric cleanly before the trial expires.

## 1. Design Rules Preventing Lock-In

1. **Open formats only**: Bronze uses UTF-8 JSONL (or Parquet); Silver and Gold use open Delta Lake tables.
2. **Zero proprietary notebook logic**: Core logic lives in `data-platform/src/slash_de/` and `data-platform/notebooks/NB_01..NB_03`, free of Fabric-only helpers (`mssparkutils`).
3. **Separate prefix**: Production-aligned tables use `prod_` (`prod_bronze_*`, `prod_silver_*`) so your earlier synthetic prototype tables are never mixed into real analytics.
4. **Operational independence**: User login, Google OAuth2, campaigns, applications, and submissions stay in PostgreSQL/SQLite. If Fabric goes offline or expires, the web app keeps working completely.
5. **No PII or OAuth tokens**: Emails, passwords, and Google/YouTube tokens are stripped before Bronze export.

## 2. Run Locally First (Zero Fabric Credits Needed)

From `s:\slash_gem\data-platform`:

```powershell
$env:PYTHONPATH = "src"
python -m slash_de.pipeline --sqlite ..\apps\api\slash_local_dev.sqlite3 --out .\local-lakehouse
```

This creates:
- `local-lakehouse/bronze/*.jsonl`
- `local-lakehouse/silver/*.jsonl`
- `local-lakehouse/gold/*.jsonl` (all 7 Gold tables)

## 3. Connect to Your Fabric Trial Workspace (`SLASH_DE`)

1. Open Microsoft Fabric -> workspace **`SLASH_DE`** -> lakehouse **`SLASH_Lakehouse`**.
2. Upload `local-lakehouse/bronze/*.jsonl` into **`Files/prod/bronze/`** (or connect a Data Factory Copy/Pipeline reading from your PostgreSQL/Supabase replica or S3/ADLS staging bucket).
3. Import these three notebooks into `SLASH_DE` and attach `SLASH_Lakehouse`:
   - `data-platform/notebooks/NB_01_Bronze_Ingestion.py`
   - `data-platform/notebooks/NB_02_Silver_Validation.py`
   - `data-platform/notebooks/NB_03_Gold_Analytics.py`
4. Create a Fabric Pipeline **`PL_SLASH_Prod_Pipeline`** chaining:
   `NB_01_Bronze_Ingestion` -> `NB_02_Silver_Validation` -> `NB_03_Gold_Analytics`
5. Build your Power BI Semantic Model / Report strictly on the 7 `gold_*` tables (never on prototype tables).

## 4. Zero-Pain Exit Plan (Before Your Fabric Trial Ends!)

Run this 1 week before trial expiry:

1. **Export open data from OneLake**:
   - Using Azure Storage Explorer, `azcopy`, or Fabric OneLake File Explorer on Windows, copy:
     - `SLASH_Lakehouse/Files/prod/bronze/`
     - `SLASH_Lakehouse/Tables/gold_*` (standard Delta Lake folders = Parquet + `_delta_log`)
2. **Export Power BI definitions**: download `.pbix` / `.pbip` files locally.
3. **Switch destination with zero code rewrite**:
   - **Option A (Free / Self-hosted)**: DuckDB + Metabase/Evidence reading `gold_*/` Parquet directly via `sql/gold_views.sql` and `python -m slash_de.pipeline`.
   - **Option B (Databricks / Snowflake / BigQuery)**: upload the exact same `Files/prod/bronze/` and `Tables/gold_*` Delta folders to S3/ADLS/GCS and register them as external tables.
   - **Option C (Supabase / PostgreSQL)**: load the 7 Gold tables into an `analytics` schema using `COPY` / `psycopg`.
4. **Update env vars only**:
   - Set `SLASH_DE_STORAGE_BACKEND` and `SLASH_DE_BRONZE_URI` / `SLASH_DE_SILVER_URI` / `SLASH_DE_GOLD_URI` (or set `FABRIC_EXPORT_ENABLED=false` in `apps/api`).

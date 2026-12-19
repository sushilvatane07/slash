from dataclasses import dataclass
import os


@dataclass(frozen=True)
class DataPlatformConfig:
    """Storage-agnostic configuration for moving seamlessly off Fabric Trial."""

    storage_backend: str  # "local" | "fabric_onelake" | "adls" | "s3" | "gcs"
    bronze_uri: str
    silver_uri: str
    gold_uri: str
    table_prefix: str = "prod_"

    @classmethod
    def from_env(cls) -> "DataPlatformConfig":
        backend = os.getenv("SLASH_DE_STORAGE_BACKEND", "local").strip().lower()
        base = os.getenv("SLASH_DE_BASE_URI", "./local-lakehouse").rstrip("/")
        return cls(
            storage_backend=backend,
            bronze_uri=os.getenv("SLASH_DE_BRONZE_URI", f"{base}/bronze"),
            silver_uri=os.getenv("SLASH_DE_SILVER_URI", f"{base}/silver"),
            gold_uri=os.getenv("SLASH_DE_GOLD_URI", f"{base}/gold"),
            table_prefix=os.getenv("SLASH_DE_TABLE_PREFIX", "prod_"),
        )

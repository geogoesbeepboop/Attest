from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ATTEST_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://attest:attest@localhost:5434/attest"
    # HMAC key for Warrant receipt signatures. Skeleton default is fine for local
    # dev; deployments must set ATTEST_RECEIPT_KEY (fail-closed check in main.py).
    receipt_key: str = "dev-only-receipt-key"
    environment: str = "dev"


settings = Settings()

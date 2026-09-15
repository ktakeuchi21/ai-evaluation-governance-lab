from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Environment is injected by Compose or uv --env-file; never read arbitrary .env implicitly.
    model_config = SettingsConfigDict(extra="ignore")
    database_url: SecretStr = SecretStr("postgresql://lab:lab_local_only@127.0.0.1:5432/lab")
    payer_service_url: str = "http://127.0.0.1:8001"
    ehr_service_url: str = "http://127.0.0.1:8002"
    document_service_url: str = "http://127.0.0.1:8003"
    communications_service_url: str = "http://127.0.0.1:8004"
    health_timeout_seconds: float = Field(default=2.0, gt=0, le=10)
    databricks_host: str = ""
    databricks_token: SecretStr = SecretStr("")
    mlflow_tracking_uri: str = ""

    @property
    def simulator_urls(self) -> dict[str, str]:
        return {
            "payer-simulator": self.payer_service_url,
            "ehr-simulator": self.ehr_service_url,
            "document-simulator": self.document_service_url,
            "communications-simulator": self.communications_service_url,
        }

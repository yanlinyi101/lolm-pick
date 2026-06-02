from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+pysqlite:///:memory:"
    weight_counter: float = 0.7
    weight_winrate: float = 0.3
    default_tier: int = 1
    default_limit: int = 10

    apns_key_path: str = ""
    apns_key_id: str = ""
    apns_team_id: str = ""
    apns_bundle_id: str = ""
    apns_use_sandbox: bool = True

    @property
    def apns_configured(self) -> bool:
        return bool(
            self.apns_key_path
            and self.apns_key_id
            and self.apns_team_id
            and self.apns_bundle_id
        )


def get_settings() -> Settings:
    return Settings()

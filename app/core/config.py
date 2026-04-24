from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "payments-service"
    api_key: str = "secret-key"

    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/payments"

    rabbit_url: str = "amqp://guest:guest@rabbitmq:5672/"
    payments_exchange: str = "payments"
    payments_new_queue: str = "payments.new"
    payments_dlq_queue: str = "payments.dlq"

    outbox_poll_interval_seconds: float = 1.0


settings = Settings()

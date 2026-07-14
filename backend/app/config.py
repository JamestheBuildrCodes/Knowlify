from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://cognivault:cognivault@localhost:5432/cognivault"
    redis_url: str = "redis://localhost:6379/0"

    # Object storage (S3-compatible: AWS S3 or Cloudflare R2)
    s3_bucket: str = "cognivault-media"
    s3_endpoint_url: str | None = None  # set for R2, leave None for AWS
    s3_access_key: str = ""
    s3_secret_key: str = ""

    # Transcription provider - pick one for MVP, Deepgram recommended
    # (cheapest batch rate as of the July 2026 pricing research: ~$0.0043-0.0046/min)
    transcription_provider: str = "deepgram"  # or "assemblyai"
    deepgram_api_key: str = ""
    assemblyai_api_key: str = ""

    # Anthropic (structured analysis + chat)
    anthropic_api_key: str = ""
    analysis_model: str = "claude-sonnet-5"
    chat_model: str = "claude-sonnet-5"

    # Stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    class Config:
        env_file = ".env"


settings = Settings()

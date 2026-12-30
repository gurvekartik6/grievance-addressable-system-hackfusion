
from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "JanSahayak AI"
    app_version: str = "0.1.0"
    environment: Literal["development", "testing", "production"] = "development"

    api_v1_prefix: str = "/api/v1"

    debug: bool = False
    log_level: str = "INFO"

    database_url: str | None = Field(default=None,repr=False)

    database_ssl: Literal["require", "verify-full", "disable"] = "require"
    object_storage_endpoint: str = ""
    object_storage_region: str = "us-east-1"
    object_storage_bucket: str = ""
    object_storage_access_key: str = Field(default="", repr=False)
    object_storage_secret_key: str = Field(default="", repr=False)
    object_storage_presign_seconds: int = Field(default=600, ge=60, le=900)
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_public_key: str = Field(default="",repr=False)
    oidc_jwks_url: str = ""
    oidc_provider: str = "oidc"
    oidc_email_claim: str = "email"
    oidc_email_verified_claim: str = "email_verified"
    oidc_auto_provision_citizens: bool = False
    staff_bootstrap_sha256: str = Field(default="",repr=False)
    durable_intake_checkpoints: bool = False
    distributed_rate_limits: bool = True
    embedded_worker: bool = True
    isolated_demo_mode: bool = False
    demo_signing_key: str = Field(default="",repr=False)
    demo_remote_test_opt_in: bool = False
    simulated_channels: bool = False
    live_channels: bool = False
    live_recipient_allowlist: dict[str, dict[str,str]] = Field(default_factory=dict,repr=False)
    resend_api_key: str = Field(default="",repr=False)
    resend_from_email: str = ""
    whatsapp_access_token: str = Field(default="",repr=False)
    whatsapp_phone_number_id: str = ""
    whatsapp_graph_version: str = ""
    whatsapp_template_name: str = ""
    whatsapp_template_language: str = "en"
    exotel_account_sid: str = ""
    exotel_stream_secret: str = Field(default="",repr=False)
    groq_api_key: str = Field(default="",repr=False)
    groq_stt_model: Literal["whisper-large-v3","whisper-large-v3-turbo"] = "whisper-large-v3"
    stt_provider: str = "sarvam"
    tts_provider: str = "sarvam"
    sarvam_api_key: str = Field(default="", repr=False)
    # JanSahayak uses one supported neural TTS model everywhere.
    sarvam_tts_model: Literal["bulbul:v3", "bulbulv3"] = "bulbul:v3"
    sarvam_tts_speaker: str = "shubh"
    twilio_verify_service_sid: str = ""
    twilio_whatsapp_from: str = ""
    twilio_content_templates: dict[str,str] = {}
    auth0_verification_token: str = Field(default="",repr=False)
    twilio_account_sid: str = ""
    twilio_api_key_sid: str = ""
    twilio_api_key_secret: str = Field(default="",repr=False)
    twilio_messaging_service_sid: str = ""
    external_intake_enabled: bool = False
    resend_receiving_address: str = ""
    production_auto_assignment: bool = False
    production_auto_inspection: bool = False
    communication_binding_secret: str = Field(default="",repr=False)
    resend_webhook_secret: str = Field(default="",repr=False)
    whatsapp_app_secret: str = Field(default="",repr=False)
    whatsapp_verify_token: str = Field(default="",repr=False)
    whatsapp_service_number: str = ""
    sms_service_number: str = ""
    twilio_auth_token: str = Field(default="",repr=False)
    twilio_webhook_url: str = ""
    n8n_outbox_mode: bool = False
    n8n_lifecycle_events: bool = False
    n8n_coordinate_notifications: bool = False
    n8n_webhook_url: str = ""
    n8n_webhook_token: str = Field(default="",repr=False)
    n8n_callback_secret: str = Field(default="",repr=False)
    n8n_delivery_status_webhook_url: str = ""
    n8n_delivery_status_webhook_token: str = Field(default="",repr=False)
    local_embedding_model_path: str = ""
    predictive_sla_enabled: bool = True
    incident_grouping_enabled: bool = True
    # Explicit operator opt-in, one execution per unique diagnostic ID.
    ai_diagnostic_run_id: str = Field(default='',max_length=80)
    ai_diagnostic_interval_minutes: int = Field(default=0, ge=0, le=60, multiple_of=15)

    # Monitoring is local by default. External exports require explicit operator configuration.
    devops_scrape_token: str = Field(default="",repr=False)
    devops_github_token: str = Field(default="",repr=False)
    devops_github_repository: str = "gurvekartik6/grievance-addressable-system-hackfusion"
    devops_otlp_endpoint: str = ""
    devops_otlp_authorization: str = Field(default="",repr=False)
    devops_trace_sample_rate: float = Field(default=0.1,ge=0,le=1)
    devops_release_sha: str = ""

    @model_validator(mode="after")
    def validate_security(self):
        # Accept the historical misspelling used in Render configuration, but
        # normalize to the provider name consumed by every voice endpoint.
        if self.tts_provider.strip().lower() in {"srvam", "sarvam"}:
            self.tts_provider = "sarvam"
        if self.stt_provider.strip().lower() in {"srvam", "sarvam"}:
            self.stt_provider = "sarvam"
        # Never allow a legacy/alternate model value to reach a TTS request.
        self.sarvam_tts_model = "bulbul:v3"
        if self.environment == 'production' and self.simulated_channels:
            raise ValueError('Simulation requires a test environment')
        if self.live_channels and (self.isolated_demo_mode or self.simulated_channels or self.environment!="production"):
            raise ValueError("Live delivery requires production and cannot mix with simulation")
        if self.external_intake_enabled and not self.live_channels:
            raise ValueError("External intake requires live channels")
        if (self.production_auto_assignment or self.production_auto_inspection) and self.environment!="production":
            raise ValueError("Production automation flags require production")
        if self.live_channels and self.live_recipient_allowlist and len(self.communication_binding_secret)<32:
            raise ValueError("Live recipient bindings require an independent secret of at least 32 characters")
        if self.n8n_callback_secret and len(self.n8n_callback_secret)<32:
            raise ValueError("n8n callback secret must contain at least 32 characters")
        if self.isolated_demo_mode:
            from sqlalchemy.engine import make_url
            host = make_url(self.database_url).host if self.database_url else None
            local = host in ("localhost", "127.0.0.1", "::1")
            # Pin remote demo access to the independently verified non-production branch.
            remote = (self.demo_remote_test_opt_in and host == "ep-broad-salad-bcrqe5th.c-16.us-east-1.aws.neon.tech" and self.database_ssl == "verify-full" and self.cors_origins == ["http://localhost:3000"] and not self.debug)
            if self.environment != "testing" or not (local or remote) or len(self.demo_signing_key)<32:
                raise ValueError("Demo identities require an isolated testing database and independent signing key")
        if self.environment == "production" and (self.database_ssl != "verify-full" or self.debug):
            raise ValueError("Production requires database TLS and debug disabled")
        if self.environment == "production":
            if not (self.oidc_issuer.startswith("https://") and self.oidc_audience and self.oidc_jwks_url.startswith("https://")):
                raise ValueError("Production requires HTTPS OIDC issuer and JWKS configuration")
            if any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production requires HTTPS origins")
        return self

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached application settings instance."""
    return Settings()


settings = get_settings()

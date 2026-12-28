import os
from pathlib import Path
from urllib.parse import urlparse
import json
from dotenv import load_dotenv


_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ENV_PATH)


def _get_env(name: str, default: str | None = None, required: bool = False) -> str | None:
    value = os.getenv(name, default)
    if required and (value is None or value == ""):
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


class Settings:
    def __init__(self) -> None:
        self.environment = _get_env("APP_ENV", "development")
        # Secure cookies are only sent over HTTPS. On by default in production; also
        # turn on with COOKIE_SECURE=true wherever the app is served over HTTPS (robo's gateway).
        self.cookie_secure = self.environment == "production" or (
            (_get_env("COOKIE_SECURE", "false") or "false").strip().lower() in {"1", "true", "yes", "on"})
        
        # Database
        self.database_url = _get_env("DATABASE_URL", "sqlite:///./app.db")
        
        # Security
        self.secret_key = _get_env("SECRET_KEY", required=True)
        self.jwt_algorithm = _get_env("JWT_ALGORITHM", "HS256")
        self.access_token_expire_minutes = int(_get_env("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
        # Sliding idle timeout (untouched browser logs out) and hard cap for one sign-in (full workday).
        self.session_idle_minutes = int(_get_env("SESSION_IDLE_MINUTES", "60"))
        self.session_max_hours = int(_get_env("SESSION_MAX_HOURS", "12"))

        # Azure AD
        self.azure_client_id = _get_env("AZURE_CLIENT_ID", required=True)
        self.azure_tenant_id = _get_env("AZURE_TENANT_ID", required=True)
        self.azure_client_secret = _get_env("AZURE_CLIENT_SECRET", required=True)
        self.backend_base_url = _get_env("BACKEND_BASE_URL", "http://localhost:8002")
        self.azure_redirect_uri = _get_env(
            "AZURE_REDIRECT_URI",
            f"{self.backend_base_url.rstrip('/')}/auth/azure/callback",
        )
        self.azure_post_login_redirect_url = _get_env("AZURE_POST_LOGIN_REDIRECT_URL")
        self.azure_fallback_role = _get_env("AZURE_FALLBACK_ROLE", "client")
        self.azure_role_priority = [
            role.strip()
            for role in (_get_env("AZURE_ROLE_PRIORITY", "admin,lawyer,accounting,other,case manager,client") or "").split(",")
            if role.strip()
        ]
        self.azure_allowed_group_ids = {
            group_id.strip()
            for group_id in (_get_env("AZURE_ALLOWED_GROUP_IDS", "") or "").split(",")
            if group_id.strip()
        }
        group_role_map_raw = _get_env("AZURE_GROUP_ROLE_MAP", "{}") or "{}"
        try:
            parsed_group_role_map = json.loads(group_role_map_raw)
            if not isinstance(parsed_group_role_map, dict):
                raise ValueError("AZURE_GROUP_ROLE_MAP must be a JSON object")
            self.azure_group_role_map = {
                str(group_id): str(role)
                for group_id, role in parsed_group_role_map.items()
            }
        except Exception as exc:
            raise RuntimeError(f"Invalid AZURE_GROUP_ROLE_MAP: {exc}") from exc

        self.invite_expiry_days = int(_get_env("INVITE_EXPIRY_DAYS", "7"))
        self.invite_manage_permission = _get_env("INVITE_MANAGE_PERMISSION", "invites:manage")

        # Auth cookies
        self.auth_cookie_name = _get_env("AUTH_COOKIE_NAME", "access_token")
        self.refresh_cookie_name = _get_env("REFRESH_COOKIE_NAME", "refresh_token")

        # Twilio (optional)
        self.twilio_account_sid = _get_env("TWILIO_ACCOUNT_SID")
        self.twilio_auth_token = _get_env("TWILIO_AUTH_TOKEN")
        self.twilio_phone_number = _get_env("TWILIO_PHONE_NUMBER")
        # Preferred: send through the Twilio Messaging Service (MG...). The firm's number
        # belongs to the "DSS Client Portal" service, and sending "from" the number
        # directly fails with error 21606 while it is in a service.
        self.twilio_messaging_service_sid = _get_env("TWILIO_MESSAGING_SERVICE_SID")
        self.sms_sender_name = _get_env("SMS_SENDER_NAME", "Davis, Saperstein & Salomon")
        # Cases stay hidden (no Cases menu, no linking texts to cases) until Phase 2 turns
        # them on. The first rollout is the intake team, working with leads only.
        # Where uploaded files are kept. Local disk on robo; Azure private storage before go-live (task 4.5).
        self.upload_directory = _get_env("UPLOAD_DIRECTORY", "uploads")
        # Email-and-password sign-in. Turn off (PASSWORD_LOGIN_ENABLED=false) once Microsoft
        # sign-in works: then only firm accounts can sign in, and the test accounts can't.
        self.password_login_enabled = (_get_env("PASSWORD_LOGIN_ENABLED", "true") or "true").strip().lower() in {"1", "true", "yes", "on"}
        # Texts written to LeadBase's SMS History by the bridge (task 2.9). Off unless turned on.
        #   SMS_HISTORY_SINCE: only texts from this moment (ISO date/time, UTC) are written,
        #     so earlier test traffic never reaches LeadBase. Required when enabled.
        #   SMS_HISTORY_INCLUDE_SIMULATED: also write texts that were only simulated (testing).
        #   SMS_HISTORY_ONLY_LEADS: comma-separated lead numbers; empty = every LeadBase lead.
        truthy = {"1", "true", "yes", "on"}
        self.sms_history_enabled = (_get_env("SMS_HISTORY_ENABLED", "false") or "").strip().lower() in truthy
        self.sms_history_since = (_get_env("SMS_HISTORY_SINCE", "") or "").strip()
        self.sms_history_include_simulated = (_get_env("SMS_HISTORY_INCLUDE_SIMULATED", "false") or "").strip().lower() in truthy
        self.sms_history_only_leads = [x.strip() for x in (_get_env("SMS_HISTORY_ONLY_LEADS", "") or "").split(",") if x.strip()]
        # AI that reads uploaded documents. Only the readers listed here (comma-separated) can
        # be chosen in Admin settings: list one only once the firm has approved it for client and
        # medical documents. Empty = documents are never read by AI. "test" makes values up.
        self.document_readers_approved = [
            x.strip() for x in (_get_env("DOCUMENT_READERS_APPROVED", "") or "").split(",") if x.strip()]
        # How long to wait after an upload, so the front and back of a card are read together.
        self.document_reading_delay_seconds = int(_get_env("DOCUMENT_READING_DELAY_SECONDS", "20") or "20")
        self.document_reading_worker = (_get_env("DOCUMENT_READING_WORKER", "true") or "true").strip().lower() in truthy
        # The robo bridge proves who it is with this key (X-Bridge-Key header). Empty = bridge refused.
        self.bridge_api_key = _get_env("BRIDGE_API_KEY", "")
        self.cases_enabled = (_get_env("CASES_ENABLED", "false") or "false").strip().lower() in {"1", "true", "yes", "on"}
        twilio_validate_signature = (_get_env("TWILIO_VALIDATE_SIGNATURE", "true") or "true").strip().lower()
        self.twilio_validate_signature = twilio_validate_signature in {"1", "true", "yes", "on"}

        # URLs / CORS
        self.client_base_url = _get_env("CLIENT_BASE_URL", "http://localhost:5173")
        if not self.azure_post_login_redirect_url:
            self.azure_post_login_redirect_url = f"{self.client_base_url.rstrip('/')}/dashboard"
        cors = _get_env(
            "CORS_ALLOW_ORIGINS",
            "http://localhost:3000,http://localhost:5173,http://0.0.0.0:8002,http://127.0.0.1:8002",
        )
        self.cors_allow_origins = [origin.strip() for origin in cors.split(",") if origin.strip()]

        # Cookie SameSite: default to "lax" (strong CSRF defense for same-origin gateways like robo
        # and localhost). Automatically uses "none" only in split-domain production unless overridden.
        explicit_samesite = (_get_env("COOKIE_SAMESITE", "") or "").strip().lower()
        if explicit_samesite in {"lax", "strict", "none"}:
            self.cookie_samesite = explicit_samesite
        else:
            client_host = (urlparse(self.client_base_url).hostname or "").lower()
            backend_host = (urlparse(self.backend_base_url).hostname or "").lower()
            split_domain_prod = self.environment == "production" and bool(client_host and backend_host and client_host != backend_host)
            self.cookie_samesite = "none" if split_domain_prod else "lax"


_SETTINGS: Settings | None = None


def get_settings() -> Settings:
    global _SETTINGS
    if _SETTINGS is None:
        _SETTINGS = Settings()
    return _SETTINGS

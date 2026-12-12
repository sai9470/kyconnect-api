from typing import Any

from app.core.config import get_settings
from app.infrastructure.integrations.base import IntegrationResult


def _disabled(name: str) -> IntegrationResult:
    return IntegrationResult(
        ok=False,
        disabled=True,
        message=f"{name} integration is a placeholder. Set the provider env flag to enable.",
    )


class StubEmail:
    def send(self, to: str, subject: str, body: str) -> IntegrationResult:
        settings = get_settings()
        if settings.email_provider == "stub":
            return IntegrationResult(
                ok=True,
                disabled=True,
                message=f"[stub email] Would send to {to}: {subject}",
                data={"to": to, "subject": subject, "body_preview": body[:120]},
            )
        return _disabled("Email")


class StubLinkedInOAuth:
    def authorize_url(self, state: str) -> IntegrationResult:
        if not get_settings().linkedin_oauth_enabled:
            return _disabled("LinkedIn OAuth")
        return IntegrationResult(ok=True, data={"authorize_url": f"https://linkedin.example/oauth?state={state}"})

    def exchange_code(self, code: str) -> IntegrationResult:
        if not get_settings().linkedin_oauth_enabled:
            return _disabled("LinkedIn OAuth")
        return IntegrationResult(
            ok=True,
            data={"email": "linkedin.user@example.com", "full_name": "LinkedIn User", "code": code},
        )


class StubStorage:
    def upload(self, key: str, content: bytes, content_type: str) -> IntegrationResult:
        if not get_settings().s3_enabled:
            return IntegrationResult(
                ok=True,
                disabled=True,
                message="S3 placeholder — file accepted in memory only",
                data={"key": key, "bytes": len(content), "content_type": content_type, "url": f"stub://{key}"},
            )
        return _disabled("S3")

    def signed_url(self, key: str) -> IntegrationResult:
        if not get_settings().s3_enabled:
            return IntegrationResult(ok=True, disabled=True, data={"url": f"stub://{key}"})
        return _disabled("S3")


class StubPayments:
    def create_checkout(self, org_id: str, plan: str) -> IntegrationResult:
        if not get_settings().stripe_enabled:
            return IntegrationResult(
                ok=True,
                disabled=True,
                message="Stripe placeholder",
                data={"checkout_url": f"https://checkout.stripe.example/{org_id}/{plan}"},
            )
        return _disabled("Stripe")


class StubIdv:
    def start_verification(self, user_id: str) -> IntegrationResult:
        if not get_settings().idv_enabled:
            return IntegrationResult(
                ok=True,
                disabled=True,
                message="IDV placeholder",
                data={"session_id": f"idv-stub-{user_id}"},
            )
        return _disabled("IDV")


class StubRealtimeChat:
    def publish(self, channel: str, event: str, payload: dict[str, Any]) -> IntegrationResult:
        if not get_settings().realtime_chat_enabled:
            return IntegrationResult(
                ok=True,
                disabled=True,
                message="Realtime chat placeholder — use REST messages for now",
                data={"channel": channel, "event": event, "payload": payload},
            )
        return _disabled("Realtime chat")


email_port = StubEmail()
linkedin_port = StubLinkedInOAuth()
storage_port = StubStorage()
payments_port = StubPayments()
idv_port = StubIdv()
realtime_port = StubRealtimeChat()

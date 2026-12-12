from dataclasses import dataclass
from typing import Any, Optional, Protocol


@dataclass
class IntegrationResult:
    ok: bool
    disabled: bool = False
    message: str = ""
    data: Optional[dict[str, Any]] = None


class EmailPort(Protocol):
    def send(self, to: str, subject: str, body: str) -> IntegrationResult: ...


class LinkedInOAuthPort(Protocol):
    def authorize_url(self, state: str) -> IntegrationResult: ...
    def exchange_code(self, code: str) -> IntegrationResult: ...


class StoragePort(Protocol):
    def upload(self, key: str, content: bytes, content_type: str) -> IntegrationResult: ...
    def signed_url(self, key: str) -> IntegrationResult: ...


class PaymentsPort(Protocol):
    def create_checkout(self, org_id: str, plan: str) -> IntegrationResult: ...


class IdvPort(Protocol):
    def start_verification(self, user_id: str) -> IntegrationResult: ...


class RealtimeChatPort(Protocol):
    def publish(self, channel: str, event: str, payload: dict[str, Any]) -> IntegrationResult: ...

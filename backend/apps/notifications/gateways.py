from dataclasses import dataclass
from typing import Protocol

from django.conf import settings


class PushGatewayDisabledError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class PushTarget:
    installation_id: str
    title: str
    body: str
    link: str
    data: dict[str, str]


@dataclass(frozen=True, slots=True)
class PushSendResult:
    installation_id: str
    success: bool
    message_id: str = ""
    error_code: str = ""
    error_message: str = ""
    invalid_registration: bool = False


class PushGateway(Protocol):
    def send(self, targets: list[PushTarget]) -> list[PushSendResult]: ...


def _is_invalid_registration(error: BaseException) -> bool:
    error_code = str(getattr(error, "code", "")).lower()
    class_name = error.__class__.__name__.lower()
    message = str(error).lower()
    markers = (
        "unregistered",
        "not_found",
        "not-found",
        "registration-token-not-registered",
        "invalid-registration",
    )
    return any(
        marker in error_code or marker in class_name or marker in message for marker in markers
    )


class FirebasePushGateway:
    def send(self, targets: list[PushTarget]) -> list[PushSendResult]:
        if not settings.FCM_ENABLED:
            raise PushGatewayDisabledError("Firebase Cloud Messaging is disabled.")
        if not targets:
            return []

        import firebase_admin  # type: ignore[import-untyped]
        from firebase_admin import messaging

        try:
            app = firebase_admin.get_app()
        except ValueError:
            options = (
                {"projectId": settings.FIREBASE_PROJECT_ID}
                if settings.FIREBASE_PROJECT_ID
                else None
            )
            app = firebase_admin.initialize_app(options=options)

        results: list[PushSendResult] = []
        for chunk_start in range(0, len(targets), 500):
            chunk = targets[chunk_start : chunk_start + 500]
            messages = [
                messaging.Message(
                    notification=messaging.Notification(title=target.title, body=target.body),
                    data=target.data,
                    webpush=messaging.WebpushConfig(
                        fcm_options=messaging.WebpushFCMOptions(link=target.link),
                    ),
                    fid=target.installation_id,
                )
                for target in chunk
            ]
            response = messaging.send_each(messages, app=app)
            for target, send_response in zip(chunk, response.responses, strict=True):
                error = send_response.exception
                results.append(
                    PushSendResult(
                        installation_id=target.installation_id,
                        success=send_response.success,
                        message_id=send_response.message_id or "",
                        error_code=str(getattr(error, "code", "")) if error else "",
                        error_message=str(error) if error else "",
                        invalid_registration=bool(error and _is_invalid_registration(error)),
                    )
                )
        return results


def get_push_gateway() -> PushGateway:
    return FirebasePushGateway()

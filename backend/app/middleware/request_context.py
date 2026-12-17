
from contextvars import ContextVar
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_context: ContextVar[str | None] = ContextVar(
    "request_id",
    default=None,
)


class RequestContextMiddleware:
    """Attach a correlation ID to every HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        token = request_id_context.set(request_id)

        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id

        started=False
        async def send_with_request_id(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started=True
                headers = list(message.get("headers", []))
                headers = [(k, v) for k, v in headers if k.lower() != b'x-request-id']
                headers.append((b'x-request-id', request_id.encode('ascii')))
                # Sensitive authenticated projections and errors must not be cached.
                if any(k.lower() == b'authorization' for k, _ in scope.get('headers', [])):
                    headers = [(k, v) for k, v in headers if k.lower() != b'cache-control']
                    headers.append((b'cache-control', b'no-store, private'))
                message["headers"] = headers

            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception as exc:
            if started: raise
            from starlette.requests import Request
            from backend.app.core.error_handlers import unexpected_exception_handler
            response=await unexpected_exception_handler(Request(scope,receive),exc)
            await response(scope,receive,send_with_request_id)
        finally:
            request_id_context.reset(token)

"""CORS for two kinds of caller: the admin console (a fixed list of origins) and the public widget."""

from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

WIDGET_METHODS = "GET, POST"
WIDGET_HEADERS = "Content-Type, X-Visitor-Id"


class SplitCORSMiddleware:
    """Applies the admin CORS policy everywhere except under `public_prefix`.

    Widget routes reflect any Origin back so the widget can read responses from any site. That's not
    where access is decided: each widget endpoint checks the Origin against the bot's allowed domains
    and refuses others. Widget requests carry no cookies or credentials, so nothing ambient leaks.
    """

    def __init__(self, app: ASGIApp, *, public_prefix: str, **admin_cors) -> None:
        self.app = app
        self.public_prefix = public_prefix
        self.admin = CORSMiddleware(app, **admin_cors)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(self.public_prefix):
            await self.admin(scope, receive, send)
            return
        origin = Headers(scope=scope).get("origin")
        if origin is None:
            await self.app(scope, receive, send)
            return

        if scope["method"] == "OPTIONS" and "access-control-request-method" in Headers(scope=scope):
            preflight = Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Allow-Methods": WIDGET_METHODS,
                    "Access-Control-Allow-Headers": WIDGET_HEADERS,
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                },
            )
            await preflight(scope, receive, send)
            return

        async def send_with_cors(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Access-Control-Allow-Origin"] = origin
                headers.add_vary_header("Origin")
            await send(message)

        await self.app(scope, receive, send_with_cors)

"""Ephemeral, cookie-scoped storage for the public synthetic demo."""
import os
import secrets
from contextvars import ContextVar
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

COOKIE = "adpilot_demo"
TTL = 3600
MAX_VISITORS = 128
MAX_BODY = 2_200_000
workspace = ContextVar("adpilot_demo_workspace", default=None)


def enabled():
    return os.getenv("ADPILOT_PUBLIC_DEMO") == "1"


class DemoIsolation:
    def __init__(self, app):
        self.app = app
        self.sessions = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not enabled():
            await self.app(scope, receive, send)
            return
        path, method = scope["path"], scope["method"]
        if path.startswith("/api/v1/google-ads") or path in {
            "/api/v1/copilot/usage", "/api/v1/copilot/plan", "/api/v1/copilot/answer",
        }:
            await JSONResponse({"detail": "Cloud features are disabled in the public demo."}, 404)(scope, receive, send)
            return
        if not (path == "/" or path.startswith("/api/v1/")):
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive)
        now = monotonic()
        for token, session in list(self.sessions.items()):
            if session["expires"] <= now and not session["active"]:
                session["dir"].cleanup()
                del self.sessions[token]
        token = request.cookies.get(COOKIE)
        session = self.sessions.get(token)
        fresh = session is None or session["expires"] <= now
        if fresh:
            if path != "/" or method != "GET":
                await JSONResponse({"detail": "Open the dashboard to start or refresh your demo workspace."}, 403)(scope, receive, send)
                return
            if len(self.sessions) >= MAX_VISITORS:
                await JSONResponse({"detail": "The demo is busy. Try again later."}, 503)(scope, receive, send)
                return
            token = secrets.token_urlsafe(32)
            session = {"dir": TemporaryDirectory(prefix="adpilot-demo-"), "expires": now + TTL, "active": 0}
            self.sessions[token] = session

        if method in {"POST", "PATCH", "PUT", "DELETE"}:
            host = request.headers.get("host")
            origin = request.headers.get("origin")
            if origin and origin not in {f"https://{host}", f"http://{host}"}:
                await JSONResponse({"detail": "Submit changes from the demo dashboard."}, 403)(scope, receive, send)
                return
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BODY:
                    await JSONResponse({"detail": "Demo request exceeds the upload limit."}, 413)(scope, receive, send)
                    return
                body.extend(chunk)

            source_receive = receive
            buffered = bytes(body)

            async def receive_body():
                nonlocal buffered
                if buffered is None:
                    return await source_receive()
                message = {"type": "http.request", "body": buffered, "more_body": False}
                buffered = None
                return message

            receive = receive_body
        if self.sessions.get(token) is not session:
            await JSONResponse({"detail": "Reload the dashboard to refresh your demo workspace."}, 403)(scope, receive, send)
            return
        async def send_private(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["cache-control"] = "no-store"
                if fresh:
                    cookie = Response()
                    cookie.set_cookie(COOKIE, token, max_age=TTL, httponly=True, samesite="strict",
                                      secure=request.url.hostname not in {"localhost", "127.0.0.1", "::1"})
                    headers.append("set-cookie", cookie.headers["set-cookie"])
            await send(message)

        session["active"] += 1
        context = workspace.set(Path(session["dir"].name) / "actions.sqlite")
        try:
            await self.app(scope, receive, send_private)
        finally:
            workspace.reset(context)
            session["active"] -= 1

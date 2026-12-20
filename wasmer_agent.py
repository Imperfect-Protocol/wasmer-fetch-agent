"""Wasmer runtime helpers for uAgent apps.

Bundled in the sadhbh-c0d3/fetch-agent Wasmer package (as
``/vendor/wasmer_agent.py``) so Wasmer-hosted apps get:

- **Custom connection mode** — the agent is reachable at its public Wasmer
  URL instead of polling an Agentverse mailbox. Set ``AGENT_PUBLIC_URL``
  (base public URL; ``/submit`` is appended) or ``AGENT_CUSTOM_ENDPOINT``
  (explicit full endpoint). Under WASIX Custom is the default when
  ``AGENT_PUBLIC_URL`` is set; set ``AGENT_CONNECTION=mailbox``/``proxy``
  to disable it.
- **Admin REST endpoints** — ``POST /admin/stop`` and ``POST /admin/start``
  to disconnect/reconnect a mailbox client, gated by ``ADMIN_APIKEY`` when
  set in the environment (never read from .env).
"""

import asyncio
import os
import sys
import urllib.parse


def custom_endpoint():
    """Return the public ``/submit`` endpoint for Custom mode, or None to
    keep the uagents default (mailbox/proxy).

    - ``AGENT_CUSTOM_ENDPOINT`` overrides directly.
    - ``AGENT_CONNECTION=mailbox|proxy`` disables Custom.
    - ``AGENT_PUBLIC_URL`` supplies the base public URL; ``/submit`` is
      appended. Under WASIX (Wasmer) Custom is the default when it is set;
      outside WASIX Custom is opt-in via ``AGENT_CONNECTION=custom``.
    """
    explicit = os.getenv("AGENT_CUSTOM_ENDPOINT", "").strip()
    if explicit:
        return explicit
    mode = os.getenv("AGENT_CONNECTION", "").strip().lower()
    if mode in ("mailbox", "proxy"):
        return None
    public = os.getenv("AGENT_PUBLIC_URL", "").strip()
    if public and (mode == "custom" or sys.platform == "wasix"):
        return public.rstrip("/") + "/submit"
    return None


_ASGI_PATCHED = False


def allow_remote_connect():
    """Let the Agentverse Inspector connect from a browser to a public URL.

    uagents' ASGI server rejects reserved endpoints (/connect, /disconnect,
    /messages) unless the client is 127.0.0.1. On Wasmer the inspector runs
    in the user's browser and calls https://.../connect directly, so treat
    /connect and /disconnect as local (both still require a valid Agentverse
    user token and the agent's identity proof).
    """
    global _ASGI_PATCHED
    if _ASGI_PATCHED:
        return
    try:
        from uagents.asgi import ASGIServer
    except Exception:
        return
    original = ASGIServer.__call__
    if getattr(original, "_wasmer_remote_connect", False):
        _ASGI_PATCHED = True
        return

    async def _asgi_call(self, scope, receive, send):
        if scope.get("type") == "http" and scope.get("path") in ("/connect", "/disconnect"):
            scope = dict(scope)
            scope["client"] = ("127.0.0.1", 0)
        return await original(self, scope, receive, send)

    _asgi_call._wasmer_remote_connect = True
    ASGIServer.__call__ = _asgi_call
    _ASGI_PATCHED = True


def attach_admin(agent):
    """Register POST /admin/stop and POST /admin/start on a uAgent."""
    allow_remote_connect()
    from uagents_core.models import Model

    class AdminRequest(Model):
        apikey: str = ""
        token: str = ""

    class AdminResponse(Model):
        status: str
        mailbox: str = ""

    class HealthResponse(Model):
        status: str
        agent: str = ""
        inspector: str = ""

    class InspectorResponse(Model):
        url: str
        address: str = ""

    def _inspector_url():
        public_url = os.getenv("AGENT_PUBLIC_URL", "").strip()
        agentverse = getattr(agent, "_agentverse", None)
        base = str(getattr(agentverse, "url", "") or "https://agentverse.ai").rstrip("/")
        query = f"address={agent.address}"
        if public_url:
            escaped_uri = urllib.parse.quote(public_url, safe="/")
            query = f"uri={escaped_uri}&{query}"
        return f"{base}/inspect/?{query}"

    async def _handle_root(ctx):
        return HealthResponse(status="ok", agent=agent.address,
                              inspector=_inspector_url())

    async def _handle_inspector(ctx):
        return InspectorResponse(url=_inspector_url(), address=agent.address)

    # Wasmer Edge health-checks the app root; answer 200 so the instance is
    # not restarted while idle. GET /inspector returns the Agentverse
    # inspector URL pointing at the public Wasmer endpoint.
    agent.on_rest_get("/", HealthResponse)(_handle_root)
    agent.on_rest_get("/inspector", InspectorResponse)(_handle_inspector)

    def _mailbox_tasks():
        found = []
        for task in asyncio.all_tasks():
            if task.done():
                continue
            coro = task.get_coro()
            code = getattr(coro, "cr_code", None)
            qualname = getattr(code, "co_qualname", "") or getattr(coro, "__qualname__", "")
            if "_check_mailbox_loop" in str(qualname):
                found.append(task)
        return found

    def _authorized(request):
        expected = os.getenv("ADMIN_APIKEY", "").strip()
        if not expected:
            return True
        provided = getattr(request, "apikey", "") or getattr(request, "token", "")
        return provided == expected

    async def _update_status_best_effort(ctx, active):
        update = getattr(agent, "_update_agent_status", None)
        if update is None:
            return
        try:
            await asyncio.wait_for(update(active), timeout=5.0)
        except Exception as exc:
            ctx.logger.info(f"admin: status update skipped ({type(exc).__name__})")

    async def _handle_stop(ctx, request):
        if not _authorized(request):
            return AdminResponse(status="unauthorized")
        has_mailbox = getattr(agent, "_mailbox_client", None) is not None
        tasks = _mailbox_tasks()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await _update_status_best_effort(ctx, False)
        if tasks:
            ctx.logger.info("admin/stop: mailbox disconnected")
            return AdminResponse(status="stopped", mailbox="disconnected")
        if not has_mailbox:
            ctx.logger.info("admin/stop: inactive (custom endpoint; no mailbox)")
            return AdminResponse(status="stopped", mailbox="none")
        ctx.logger.info("admin/stop: mailbox already stopped")
        return AdminResponse(status="already_stopped", mailbox="disconnected")

    async def _handle_start(ctx, request):
        if not _authorized(request):
            return AdminResponse(status="unauthorized")
        mailbox = getattr(agent, "_mailbox_client", None)
        if mailbox is None:
            await _update_status_best_effort(ctx, True)
            ctx.logger.info("admin/start: active (custom endpoint; no mailbox)")
            return AdminResponse(status="started", mailbox="none")
        if _mailbox_tasks():
            return AdminResponse(status="already_started", mailbox="connected")
        await mailbox.run()
        await _update_status_best_effort(ctx, True)
        ctx.logger.info("admin/start: mailbox connected")
        return AdminResponse(status="started", mailbox="connected")

    agent.on_rest_post("/admin/stop", AdminRequest, AdminResponse)(_handle_stop)
    agent.on_rest_post("/admin/start", AdminRequest, AdminResponse)(_handle_start)

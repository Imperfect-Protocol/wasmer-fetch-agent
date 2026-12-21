"""Wasmer Edge entry point for a uAgent on the fetch-agent WASIX runtime.

The app wasmer.toml points main-args at /app/wasmer_main.py. agent.py stays
the shared module AND the Agentverse entry; everything Wasmer-specific
lives here:

- Custom connection mode — the agent serves at the public Wasmer URL
  (/submit) instead of polling an Agentverse mailbox.
- Admin REST endpoints — POST /admin/stop and POST /admin/start.
- Inspector link pointing at the public Wasmer URL.
- Remote /connect patch so the browser Inspector can reach the agent.
"""

import asyncio
import os
import sys
import urllib.parse

if sys.platform == "wasix":
    # WASIX gRPC contract queries block during Agent init; the Almanac
    # contract is not used by a mailbox agent — skip the probe.
    import uagents.agent as _uagents_agent
    _uagents_agent.get_almanac_contract = lambda *args, **kwargs: None

# Bundled at /vendor/wasmer_agent.py by the sadhbh-c0d3/fetch-agent package.
import wasmer_agent

from agent import create_uagent  # /app/agent.py — shared module, Agentverse entry


def _patch_delivery_retry():
    """Retry failed outbound envelope delivery (e.g. peer endpoint 429s).

    uAgents' dispenser logs a failed HTTP POST and drops the reply. Peer
    agent webhooks such as Kitana's may briefly rate-limit (429), which
    otherwise leaves the peer waiting forever. Retry with bounded
    exponential backoff before giving up.
    """
    import uagents.communication as communication

    original = communication.send_exchange_envelope
    if getattr(original, "_syndinerd_retry", False):
        return

    async def retrying_send_exchange_envelope(*args, **kwargs):
        delay = 2.0
        result = None
        for attempt in range(6):
            result = await original(*args, **kwargs)
            status = str(getattr(result, "status", "")).lower()
            if "fail" not in status or attempt == 5:
                return result
            await asyncio.sleep(delay)
            delay = min(30.0, delay * 2)
        return result

    retrying_send_exchange_envelope._syndinerd_retry = True
    communication.send_exchange_envelope = retrying_send_exchange_envelope


def _patch_start_server(agent):
    """Point the Agentverse inspector link at the public Wasmer URL."""
    original_start_server = agent.start_server

    async def _start_server():
        public_url = os.getenv("AGENT_PUBLIC_URL", "").strip()
        if not public_url:
            await original_start_server()
            return
        if getattr(agent, "_enable_agent_inspector", True):
            inspector_url = f"{agent._agentverse.url}/inspect/"
            escaped_uri = urllib.parse.quote(public_url, safe="/")
            agent._logger.info(
                f"Agent inspector available at {inspector_url}"
                f"?uri={escaped_uri}&address={agent.address}"
            )
        await agent._server.serve()

    agent.start_server = _start_server


_patch_delivery_retry()
agent = create_uagent(endpoint=wasmer_agent.custom_endpoint())
_patch_start_server(agent)
wasmer_agent.attach_admin(agent)

if __name__ == "__main__":
    agent.run()

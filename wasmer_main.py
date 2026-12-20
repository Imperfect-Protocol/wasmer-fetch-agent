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


agent = create_uagent(endpoint=wasmer_agent.custom_endpoint())
_patch_start_server(agent)
wasmer_agent.attach_admin(agent)

if __name__ == "__main__":
    agent.run()

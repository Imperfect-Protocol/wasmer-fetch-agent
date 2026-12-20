# sadhbh-c0d3/fetch-agent

A self-contained **Python 3.13 WASIX runtime with the SyndiNERD fetch-agent
dependencies bundled** — like `python/python`, plus `uagents`, `uagents-core`
and `python-dotenv` (and everything they need) preinstalled in `/vendor`.
It contains no application code: mount your own app and run it with the
`python` module from this package.

Published to the Wasmer registry as `sadhbh-c0d3/fetch-agent` (current
version: **0.1.7**). The runtime includes the Wasmer helper module
`/vendor/wasmer_agent.py` (Custom connection mode, admin REST endpoints,
health endpoint, and the remote `/connect` patch for the Agentverse
Inspector).

- Package: https://wasmer.io/sadhbh-c0d3/fetch-agent
- Live app using it: https://syndinerd-agent.imperfectprotocol.ie
- Agent address: `agent1qv0n2atenmpqkpt6jdmq06thl4p9wracm0lpxzg0ymn26s0a29zp5zxf948`

## Use it from another Wasmer package (`wasmer.toml`)

Depend on `sadhbh-c0d3/fetch-agent`, mount your app files, and run your
script with the package's `python` module and `/vendor` on `PYTHONPATH`:

```toml
[dependencies]
"sadhbh-c0d3/fetch-agent" = "=0.1.7"

[fs]
"/app" = "./"

[[command]]
name = "run"
module = "sadhbh-c0d3/fetch-agent:python"
runner = "https://webc.org/runner/wasi"

[command.annotations.wasi]
atom = "sadhbh-c0d3/fetch-agent:python"
main-args = ["/app/agent.py"]
env = [
  "PYTHONEXECUTABLE=/bin/python3.13",
  "PYTHONPATH=/vendor:/app",
  "SSL_CERT_DIR=/etc/ssl/certs",
  "SSL_CERT_FILE=/etc/ssl/certs/ca-bundle.crt",
]
```

Then from that directory:

```sh
wasmer run --net .
```

## Use it directly

```sh
# Python with the dependencies importable
wasmer run --net sadhbh-c0d3/fetch-agent -- -c "import uagents; print('ok')"

# pip (WASIX packages are on the registry index)
wasmer run --net sadhbh-c0d3/fetch-agent --command=pip -- list
```

## What is inside

- `modules/python` + `fs/` — the Python 3.13.15 WASIX runtime, copied from
  `python/python@3.13.20` (Python-2.0 licence; see python/python).
- `vendor/` — WASIX wheels for `uagents`, `uagents-core`, `python-dotenv`
  and their dependencies, installed with:

  ```sh
  .venv/bin/python -m pip install \
    "uagents>=0.22.0" "uagents-core>=0.3.0" "python-dotenv>=1.0.0" \
    --index-url https://python-registry.wasmer.app/all/simple/ \
    --extra-index-url https://pypi.org/simple \
    --platform wasix_wasm32 --python-version 3.13 \
    --only-binary=:all: --target vendor
  ```

  Notes:
  - `grpcio` is replaced by a tiny stub (`grpc_stub.py` → `vendor/grpc`):
    gRPC contract queries hang under WASIX, and the mailbox chat agent does
    not use the Almanac contract. The stub raises `RpcError` immediately so
    uagents disables contract interactions and starts.
  - `openai` (listed in the starter requirements but not imported by the
    agent — it uses stdlib HTTP) and cosmpy's unused `virtualenv` tooling
    are omitted to keep the package small.
- `vendor/wasmer_agent.py` (source: `wasmer_agent.py`) — Wasmer runtime
  helpers:
  - **Custom connection mode** (`custom_endpoint()`): under WASIX the agent
    uses its public URL (`https://syndinerd-agent.imperfectprotocol.ie/submit`)
    as its uAgent endpoint instead of polling an Agentverse mailbox.
    Overrides:
    - `AGENT_CUSTOM_ENDPOINT` — explicit full `/submit` endpoint URL.
    - `AGENT_PUBLIC_URL` — base public URL; `/submit` is appended (defaults
      to `https://syndinerd-agent.imperfectprotocol.ie`).
    - `AGENT_CONNECTION=mailbox|proxy` — disable Custom mode.
    - Outside WASIX, Custom mode is opt-in with `AGENT_CONNECTION=custom`.
  - **Admin REST endpoints** (`attach_admin(agent)`):
    - `POST /admin/stop` — stop mailbox polling / mark inactive.
    - `POST /admin/start` — restart mailbox polling / mark active.
    - Optional `ADMIN_APIKEY` env (never in `.env`); send
      `{"apikey": "..."}` or `{"token": "..."}`. Responses include
      `{"status": "...", "mailbox": "none|disconnected|connected"}`.
  - **Health / inspector endpoints**:
    - `GET /` — `200 {"status": "ok", "agent": "...", "inspector": "..."}`
      (keeps Wasmer Edge health checks from restarting the app).
    - `GET /inspector` — `{"url": "...", "address": "..."}` Agentverse
      Inspector URL pointing at the public custom domain.
  - **Remote `/connect` patch** (`allow_remote_connect()`): uagents normally
    rejects `/connect` and `/disconnect` unless the client is `127.0.0.1`;
    the patch treats those paths as local so the browser-based Agentverse
    Inspector can connect to a public Wasmer URL. Agentverse credentials and
    identity proof are still required.
- `wasmer.toml`, `app.yaml` — package and Wasmer Edge app manifests.

## Rebuild and publish the runtime package

Bump the version in `wasmer-agent/wasmer.toml` (and in the app manifest
`wasmer.toml` dependency when consuming it), then:

```sh
cd wasmer-agent
./build.sh          # downloads Python runtime (if needed), installs WASIX wheels, bundles wasmer_agent.py
wasmer publish      # publishes sadhbh-c0d3/fetch-agent@<version> to the registry
```

Verify the published package:

```sh
wasmer package get sadhbh-c0d3/fetch-agent
wasmer package search sadhbh-c0d3/fetch-agent
```

`build.sh` uses `PYTHON=/path/to/python` to override pip's interpreter
(defaults to `../.venv/bin/python`). `wasmer whoami` must show
`sadhbh-c0d3`.

## Deploy the SyndiNERD app on Wasmer Edge (HOW TO)

The app manifest lives at the `shipmas-starter/` root (`wasmer.toml` +
`app.yaml`) and depends on the runtime package above.

1. **Point the app at the latest runtime.** In root `wasmer.toml`:

   ```toml
   [package]
   name = "sadhbh-c0d3/syndinerd-agent"
   version = "0.1.12"          # bump for every deploy

   [dependencies]
   "sadhbh-c0d3/fetch-agent" = "=0.1.7"
   ```

2. **Assemble `dist/`** (copies agent source, docs README, `.env` from the
   OS environment / `~/.syndinerd/set-vars.sh`, plus `wasmer.toml` and
   `app.yaml`):

   ```sh
   cd /Users/sadhbh/src/ImperfectProtocol/shipmas-starter
   make build
   ```

   Required runtime secrets in the build environment (never committed):
   `AGENT_SEED`, `SYNDINERD_AGENT_URL`, `SYNDINERD_API_KEY`,
   `NEBIUS_API_KEY` / `NEBIUS_MODEL_ID` (optional), `MS_PROJECT_ID` /
   `MS_INGEST_KEY` (optional). `ADMIN_APIKEY` is **not** stored in `.env`;
   pass it at request time only.

3. **Deploy to Wasmer Edge** (publishes the app package too):

   ```sh
   cd dist
   wasmer deploy --non-interactive --publish-package
   ```

   The app is `sadhbh-c0d3/syndinerd-agent` (`app_id` in `dist/app.yaml`).
   Check status with:

   ```sh
   wasmer app list
   wasmer app get sadhbh-c0d3/syndinerd-agent
   ```

4. **Custom domain + Cloudflare DNS setup** (`syndinerd-agent.imperfectprotocol.ie`):
   - The Wasmer app must have the custom domain attached (shown under
     `aliases` / `domains` in `wasmer app get sadhbh-c0d3/syndinerd-agent`).
   - In **Cloudflare dashboard → imperfectprotocol.ie → DNS → Records**,
     create/verify:
     - **Type:** `CNAME`
     - **Name:** `syndinerd-agent`
     - **Target:** the Wasmer app permalink from `wasmer app get`
       (currently `vgh0i6t5p3v3.id.wasmer.app`)
     - **Proxy status:** **DNS only** (grey cloud) — this is the live setup.
       Wasmer Edge terminates TLS and serves the uAgents HTTP endpoints
       directly. Do not use `syndinerd-agent.wasmer.app`; that hostname is
       not assigned to this app.
     - **TTL:** Auto.
   - Verify DNS + TLS:

     ```sh
     dig +short syndinerd-agent.imperfectprotocol.ie CNAME
     curl -sS https://syndinerd-agent.imperfectprotocol.ie/
     curl -sS https://syndinerd-agent.imperfectprotocol.ie/agent_info
     ```

   - **If you enable Cloudflare proxy (orange cloud):** set SSL/TLS mode to
     **Full (strict)**, preserve the Host header/SNI, disable caching for
     API paths, and exempt these paths from WAF Managed Challenges, Bot
     Fight / Super Bot Fight Mode and rate limiting:
     `/submit`, `/connect`, `/disconnect`, `/agent_info`, `/admin/*`,
     `/`, `/inspector`. Agentverse Inspector calls `/connect` from the
     browser and ASI:One posts to `/submit`; both must reach Wasmer
     unmodified (200/4xx JSON, not a Cloudflare challenge page). DNS-only
     avoids all of these issues.

5. **Connect Agentverse in Custom mode** (no mailbox polling):
   - Open the Inspector URL from `GET /inspector` (or
     `https://agentverse.ai/inspect/?uri=https%3A//syndinerd-agent.imperfectprotocol.ie&address=agent1qv0n2atenmpqkpt6jdmq06thl4p9wracm0lpxzg0ymn26s0a29zp5zxf948`).
   - Choose **Connect → Custom** and enter
     `https://syndinerd-agent.imperfectprotocol.ie/submit`.
   - `/agent_info` should show `"agent_type": "custom"` and that `/submit`
     endpoint.

6. **Control and verify the live agent** from the repo root:

   ```sh
   ./skynerd_wasmer.sh status      # GET / health + agent address + inspector URL
   ./skynerd_wasmer.sh info        # GET /agent_info
   ./skynerd_wasmer.sh inspector   # print Agentverse inspector URL
   ./skynerd_wasmer.sh ready       # HEAD /submit readiness probe
   ADMIN_APIKEY=... ./skynerd_wasmer.sh stop
   ADMIN_APIKEY=... ./skynerd_wasmer.sh start
   ```

   Override the base URL with `SKYNERD_WASMER_URL` if needed. `ADMIN_APIKEY`
   is read from the shell environment only (never `.env`).

# sadhbh-c0d3/fetch-agent

A self-contained **Python 3.13 WASIX runtime with uAgent dependencies
bundled** — like `python/python`, plus `uagents`, `uagents-core` and
`python-dotenv` (and everything they need) preinstalled in `/vendor`.
It contains no application code: mount your own app and run it with the
`python` module from this package.

Published to the Wasmer registry as `sadhbh-c0d3/fetch-agent` (current
version: **0.1.8**). The runtime includes the Wasmer helper module
`/vendor/wasmer_agent.py` (Custom connection mode, admin REST endpoints,
health endpoint, and the remote `/connect` patch for the Agentverse
Inspector).

- Package: https://wasmer.io/sadhbh-c0d3/fetch-agent

## Use it from another Wasmer package (`wasmer.toml`)

Depend on `sadhbh-c0d3/fetch-agent`, mount your app files, and run your
script with the package's `python` module and `/vendor` on `PYTHONPATH`:

```toml
[dependencies]
"sadhbh-c0d3/fetch-agent" = "=0.1.8"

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
  "AGENT_PUBLIC_URL=https://your-app.example.com",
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
    gRPC contract queries hang under WASIX, and agents using the mailbox do
    not need the Almanac contract. The stub raises `RpcError` immediately so
    uagents disables contract interactions and starts.
  - Unused virtualenv tooling pulled in by cosmpy metadata is pruned to keep
    the package small.
- `vendor/wasmer_agent.py` (source: `wasmer_agent.py`) — Wasmer runtime
  helpers:
  - **Custom connection mode** (`custom_endpoint()`): under WASIX the agent
    can use its public URL as its uAgent endpoint instead of polling an
    Agentverse mailbox. Configuration:
    - `AGENT_CUSTOM_ENDPOINT` — explicit full `/submit` endpoint URL.
    - `AGENT_PUBLIC_URL` — base public URL; `/submit` is appended. Required
      for Custom mode under WASIX (no default is baked into the runtime).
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
      Inspector URL pointing at `AGENT_PUBLIC_URL`.
  - **Remote `/connect` patch** (`allow_remote_connect()`): uagents normally
    rejects `/connect` and `/disconnect` unless the client is `127.0.0.1`;
    the patch treats those paths as local so the browser-based Agentverse
    Inspector can connect to a public Wasmer URL. Agentverse credentials and
    identity proof are still required.
- `wasmer.toml`, `app.yaml` — package manifest.

## Rebuild and publish the runtime package

Bump the version in `wasmer-agent/wasmer.toml` (and in any consuming app
manifest's dependency when consuming it), then:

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

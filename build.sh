#!/usr/bin/env bash
# Build the sadhbh-c0d3/fetch-agent Wasmer package contents:
#   - Python 3.13 WASIX runtime (modules/python + fs/) from python/python@3.13.20
#   - vendor/  WASIX wheels for uagents, uagents-core, python-dotenv (+ deps)
#
# Uses the local .venv Python for pip (it cross-installs wasix_wasm32 wheels).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
PY_PKG="python/python@3.13.20"
CACHE="$HERE/.cache/python-python"

echo "==> Python runtime from $PY_PKG"
if [ ! -f "$HERE/modules/python" ] || [ ! -d "$HERE/fs" ]; then
  rm -rf "$CACHE"
  mkdir -p "$CACHE"
  (cd "$CACHE" && wasmer package download "$PY_PKG" -o python.webc >/dev/null)
  (cd "$CACHE" && wasmer package unpack --out-dir unpacked python.webc >/dev/null)
  mkdir -p "$HERE/modules"
  cp "$CACHE/unpacked/modules/python" "$HERE/modules/python"
  rm -rf "$HERE/fs"
  cp -R "$CACHE/unpacked/fs" "$HERE/fs"
fi

echo "==> WASIX dependencies -> vendor/"
rm -rf "$HERE/vendor"
"$PYTHON" -m pip install \
  "uagents>=0.22.0" "uagents-core>=0.3.0" "python-dotenv>=1.0.0" \
  --index-url https://python-registry.wasmer.app/all/simple/ \
  --extra-index-url https://pypi.org/simple \
  --platform wasix_wasm32 \
  --python-version 3.13 \
  --only-binary=:all: \
  --target "$HERE/vendor"

echo "==> Replace grpcio with a tiny WASIX stub (gRPC hangs under WASIX)"
rm -rf "$HERE/vendor/grpc" "$HERE/vendor"/grpcio-*.dist-info
mkdir -p "$HERE/vendor/grpc"
cp "$HERE/grpc_stub.py" "$HERE/vendor/grpc/__init__.py"

echo "==> Bundle wasmer_agent helpers (Custom mode + admin endpoints)"
cp "$HERE/wasmer_agent.py" "$HERE/vendor/wasmer_agent.py"

echo "==> Prune unused virtualenv tooling pulled in by cosmpy metadata"
rm -rf "$HERE/vendor/virtualenv" "$HERE/vendor"/virtualenv-*.dist-info \
       "$HERE/vendor/distlib" "$HERE/vendor"/distlib-*.dist-info \
       "$HERE/vendor/filelock" "$HERE/vendor"/filelock-*.dist-info \
       "$HERE/vendor/platformdirs" "$HERE/vendor"/platformdirs-*.dist-info \
       "$HERE/vendor/python_discovery" "$HERE/vendor"/python_discovery-*.dist-info

find "$HERE/vendor" -name "__pycache__" -type d -prune -exec rm -rf {} +
find "$HERE/vendor" -name "*.pyc" -delete

echo "==> Done"
du -sh "$HERE/modules" "$HERE/fs" "$HERE/vendor"

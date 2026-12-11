#!/usr/bin/env bash
set -euo pipefail

uv run uvicorn stepguard.api:app --app-dir packages/python-sdk --reload --host 127.0.0.1 --port 8000 &
api_pid=$!
cleanup() {
  kill "$api_pid" 2>/dev/null || true
  wait "$api_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

pnpm --filter @stepguard/dashboard dev --host 127.0.0.1 --port 3000

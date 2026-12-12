#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "Starting HK Speed Sentinel on http://0.0.0.0:8000 ..."
exec .venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

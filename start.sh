#!/usr/bin/env bash
# LocalTeX launcher script
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

PORT="${PORT:-8080}"

# Auto-install minimal dependencies if missing
if ! python3 -c "import fastapi, uvicorn, pydantic" 2>/dev/null; then
    echo "[LocalTeX] Installing dependencies..."
    pip install -q fastapi uvicorn pydantic requests
fi

echo "=================================================="
echo "  LocalTeX Live Studio running on:                "
echo "  👉 http://localhost:${PORT}                      "
echo "=================================================="

exec python3 app.py

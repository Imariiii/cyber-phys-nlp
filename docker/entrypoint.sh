#!/usr/bin/env bash
set -euo pipefail

export OLLAMA_HOST="${OLLAMA_HOST:-0.0.0.0:11434}"

ollama serve &
OLLAMA_PID="${!}"

wait_for_ollama() {
    local max_attempts="${1:-90}"
    local attempt=1
    while [[ "${attempt}" -le "${max_attempts}" ]]; do
        if curl -sf "http://127.0.0.1:11434/api/tags" >/dev/null 2>&1; then
            return 0
        fi
        sleep 1
        attempt=$((attempt + 1))
    done
    return 1
}

if ! wait_for_ollama 90; then
    echo "Ollama не поднялся за отведённое время" >&2
    kill "${OLLAMA_PID}" 2>/dev/null || true
    exit 1
fi

ollama pull qwen2.5:0.5b

exec python3.12 -m uvicorn app.main:app --host 0.0.0.0 --port 8000

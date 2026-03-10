#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"

# Cargar variables de entorno si existe .env
if [ -f "$SCRIPT_DIR/.env" ]; then
    echo "Cargando variables desde .env..."
    export $(grep -v '^#' "$SCRIPT_DIR/.env" | xargs)
fi

# Verificar HF_TOKEN
if [ -z "$HF_TOKEN" ]; then
    echo "ADVERTENCIA: HF_TOKEN no está definido. La diarización con pyannote fallará."
    echo "Configuralo en el archivo .env o exportalo antes de ejecutar este script."
fi

echo "Iniciando backend (FastAPI)..."
cd "$BACKEND_DIR"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

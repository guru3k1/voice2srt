#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

echo "Iniciando frontend (Vite / React)..."
cd "$FRONTEND_DIR"

# Instalar dependencias si node_modules no existe
if [ ! -d "node_modules" ]; then
    echo "node_modules no encontrado. Instalando dependencias..."
    npm install
fi

npm run dev

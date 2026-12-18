#!/usr/bin/env bash
# Uso fácil: ./precificar.sh produtos.csv
# Devolve no mesmo diretório produtos-precificados.csv, a mesma planilha
# exportada da Shopify com margem, preço mínimo, preço de vitrine com
# reserva, CAC máximo e classificação por papel preenchidos.
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Uso: ./precificar.sh produtos.csv" >&2
  exit 1
fi

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INPUT="$1"
shift

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 não encontrado. Instale o Python 3 e rode de novo." >&2
  exit 1
fi

python3 "$DIR/scripts/classificar.py" "$INPUT" --planilha "$@"

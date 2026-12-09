#!/usr/bin/env bash
# Instala (la primera vez) y abre el asistente. macOS / Linux.
set -e
cd "$(dirname "$0")"

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "No encontré Python 3.10 o superior. Instálalo desde https://www.python.org/downloads/"
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Creando entorno virtual..."
  "$PY" -m venv .venv
fi

echo "Instalando dependencias (la primera vez tarda 1-3 minutos)..."
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt

if [ ! -f ".env" ]; then
  if [ -f ".env.example" ]; then cp .env.example .env; else echo "GEMINI_API_KEY=" > .env; fi
fi
if ! grep -Eq '^GEMINI_API_KEY=.+' .env; then
  echo ""
  echo "*** Abre el archivo .env y pega tu llave después de GEMINI_API_KEY= ***"
  echo "    Llave gratuita: https://aistudio.google.com/apikey"
  echo "    Luego detén la app con Ctrl+C y vuelve a correr: bash run.sh"
  echo ""
fi

echo "Abriendo http://localhost:8501 ... (Ctrl+C para detener)"
echo "Si el navegador no abre la app, entra a la dirección \"Local URL\" que aparece abajo."
( sleep 5; .venv/bin/python -m webbrowser http://localhost:8501 >/dev/null 2>&1 || true ) &
.venv/bin/python -m streamlit run app.py

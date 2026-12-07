#!/bin/bash
# MedSahayak AI — one-click start for Mac.
#   Double-click this file in Finder, or run  bash run.command  in PyCharm's Terminal tab.
#   First time: downloads Python 3.12 and the packages into .venv312 (a few minutes). After that: a few seconds.
#   The app opens http://127.0.0.1:7860 in your browser by itself. Stop it with Ctrl+C or PyCharm's red ■.
set -e
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$HOME/Library/Python/3.9/bin:$PATH"

if command -v uv >/dev/null 2>&1; then UV="uv"
elif python3 -m uv --version >/dev/null 2>&1; then UV="python3 -m uv"
else
  echo "First start: installing the small 'uv' helper..."
  if python3 -m pip install --user --quiet uv; then UV="python3 -m uv"
  else curl -LsSf https://astral.sh/uv/install.sh | sh; export PATH="$HOME/.local/bin:$PATH"; UV="uv"; fi
fi

if [ ! -x ".venv312/bin/python" ]; then
  echo "First start: setting up Python 3.12 (one time only)..."
  $UV venv --python 3.12 .venv312
fi
echo "Checking packages..."
$UV pip install --python .venv312/bin/python -r requirements.txt --quiet
export SSL_CERT_FILE="$(.venv312/bin/python -c 'import certifi; print(certifi.where())' 2>/dev/null || true)"
[ -f .env ] || cp .env.example .env
[ -e .venv ] || ln -s .venv312 .venv   # lets PyCharm's green Run button use this Python too
exec .venv312/bin/python app.py

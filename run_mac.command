#!/bin/bash
cd "$(dirname "$0")"
if [ ! -f .venv/ready ] || [ ! -x .venv/bin/python ]; then
  echo "First start: installing dependencies, this takes about a minute..."
  rm -rf .venv
  python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt && .venv/bin/python -c "import matplotlib.pyplot" && touch .venv/ready || { echo "Setup failed. Install Python 3.11+ from python.org and try again."; read -r; exit 1; }
fi
exec .venv/bin/python app.py

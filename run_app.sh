#!/usr/bin/env bash
PORT="${1:-8501}"
source .venv/bin/activate || { echo "Ative o venv primeiro (bash setup_venv.sh)"; exit 1; }
streamlit run main.py --server.port "$PORT"

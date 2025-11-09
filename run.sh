#!/usr/bin/env bash
set -e

echo "Starting backend on port 8000..."
python3 backend/main.py & 
BACKEND_PID=$!

sleep 2
echo "Starting frontend (Streamlit) on port 8501..."
streamlit run frontend/app.py --server.port 8501 --server.headless true

kill $BACKEND_PID || true

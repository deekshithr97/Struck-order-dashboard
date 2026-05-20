#!/bin/bash
# Move to the script's directory
cd "$(dirname "$0")"

echo "=========================================================="
echo " Starting Stuck Order MES Support Dashboard "
echo "=========================================================="

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "[Init] Python Virtual Environment (venv) not found. Creating..."
    python3 -m venv venv
    source venv/bin/activate
    echo "[Init] Installing required Python packages..."
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

# Ensure databases are initialized
echo "[Init] Running Database Schema Initialization..."
python3 init_db.py

# Run Flask server (background thread handles syncing)
echo "[Server] Launching Flask Dashboard on http://127.0.0.1:5001"
echo "[Server] Auto-Sync daemon thread is active (runs every 60s)"
echo "----------------------------------------------------------"
python3 app.py

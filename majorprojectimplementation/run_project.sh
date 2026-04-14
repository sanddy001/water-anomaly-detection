#!/bin/bash
echo "Starting Water Consumption Anomaly Detection System..."
echo ""
echo "Ensure you have installed dependencies: pip install -r backend/requirements.txt"
echo ""
echo "Starting Backend Server..."

# Check if python3 is available, otherwise try python
if command -v python3 &>/dev/null; then
    PYTHON_CMD=python3
else
    PYTHON_CMD=python
fi

cd backend || exit
$PYTHON_CMD -m uvicorn app.main:app --reload --port 8001 &
SERVER_PID=$!

echo ""
echo "Server should be running at http://127.0.0.1:8001"
echo "Opening Dashboard in your browser in 5 seconds..."
sleep 5
open "http://127.0.0.1:8001"

echo ""
echo "Press CTRL+C to stop the server."
wait $SERVER_PID

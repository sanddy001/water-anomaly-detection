@echo off
echo Starting Water Consumption Anomaly Detection System...
echo.
echo Ensure you have installed dependencies: pip install -r backend\requirements.txt
echo.
echo Starting Backend Server...
set PORT=%1
if "%PORT%"=="" set PORT=8001
cd backend
start "Water Anomaly Backend" python -m uvicorn app.main:app --reload --port %PORT%
cd ..
echo.
echo Server should be running at http://127.0.0.1:%PORT%
echo Opening Dashboard in your browser in 5 seconds...
timeout /t 5
start http://127.0.0.1:%PORT%
echo.
echo Done. You can verify the server by checking the opened terminal window.
pause

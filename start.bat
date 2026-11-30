@echo off
echo ========================================================
echo   Starting DEVFLOW - AI Developer Workflow Platform
echo ========================================================

echo Starting FastAPI Backend on port 8000...
start "DEVFLOW Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 2 >nul

echo Starting React Frontend on port 5173...
start "DEVFLOW Frontend" cmd /k "cd /d %~dp0 && npm run dev"

echo.
echo ========================================================
echo   DEVFLOW is running!
echo   Frontend: http://localhost:5173
echo   Backend:  http://localhost:8000
echo   API Docs: http://localhost:8000/docs
echo ========================================================
echo.
pause

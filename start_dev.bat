@echo off
echo Starting Data Analyst Agent in DEVELOPMENT mode...
echo Port: 8001 (OneDrive-safe, no reload)
echo.
call .venv\Scripts\activate.bat
uvicorn app.main:app --port 8001 --host 127.0.0.1
pause

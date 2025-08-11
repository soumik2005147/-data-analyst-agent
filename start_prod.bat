@echo off
echo Starting Data Analyst Agent in PRODUCTION mode...
echo Port: 8000 (Production configuration)
echo.
call .venv\Scripts\activate.bat
uvicorn app.main:app --port 8000 --host 0.0.0.0
pause

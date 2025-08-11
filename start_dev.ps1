# Development mode (OneDrive-safe)
echo "Starting Data Analyst Agent in DEVELOPMENT mode..."
echo "Port: 8001 (OneDrive-safe, no reload)"
.\.venv\Scripts\activate.ps1
uvicorn app.main:app --port 8001 --host 127.0.0.1

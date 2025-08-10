# Data Analyst Agent

A FastAPI-based data analysis agent that uses OpenAI's API to analyze data and answer questions.

## Features
- FastAPI server for handling data analysis requests
- OpenAI integration for intelligent data analysis
- Support for CSV and other data formats
- DuckDB integration for efficient data querying
- Proxy server for handling requests

## Setup Instructions

1. Clone the repository
```bash
git clone <repository-url>
cd data-analyst-agent
```

2. Create a virtual environment and activate it
```bash
python -m venv .venv
# On Windows
.\.venv\Scripts\activate
# On Unix or MacOS
source .venv/bin/activate
```

3. Install dependencies
```bash
pip install -r requirements.txt
```

4. Set up environment variables
Create a `.env` file with the following:
```
OPENAI_API_KEY=your_api_key_here
SLA_SECONDS=170
```

5. Run the servers
```bash
# Run main server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Run proxy server (in a separate terminal)
python -m uvicorn app.proxy:proxy_app --host 0.0.0.0 --port 8001
```

## API Usage

### Main Endpoints
- `POST /`: Main endpoint for data analysis
- `GET /health`: Health check endpoint
- `POST /echo`: Echo endpoint for testing

### Example Usage
```bash
curl -X POST "http://localhost:8000/" \
  -F "questions=@questions.txt" \
  -F "files=@data/sample-data.csv"
```

## Deployment

The project can be deployed on platforms like Render. Make sure to:
1. Set the required environment variables
2. Use the correct Python version
3. Set the startup command to run both servers

## License
MIT

import os
import sys
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app as main_app
from app.proxy import proxy_app

def run_servers():
    # Create a new FastAPI app that will host both servers
    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    # Mount both apps under different paths
    app.mount("/api", main_app)
    app.mount("/proxy", proxy_app)

    # Get port from environment variable for Render
    port = int(os.environ.get("PORT", 8000))
    
    # Run the combined server
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    run_servers()

import os
import aiohttp
import base64
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from aiofiles import open as aopen

proxy_app = FastAPI(title="Promptfoo Proxy")
proxy_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

MAIN_API_URL = "http://127.0.0.1:8000"  # Your main FastAPI endpoint

@proxy_app.post("/proxy")
async def proxy_request(payload: dict):
    try:
        # Extract question and file paths from the JSON payload
        question = payload.get("question", "")
        file_paths = payload.get("files", [])

        # Prepare the multipart form data
        data = aiohttp.FormData()
        
        # Add the question as questions.txt
        data.add_field(
            'questions',
            question,
            filename='questions.txt',
            content_type='text/plain'
        )

        # Add each file from the file paths
        for file_path in file_paths:
            if os.path.exists(file_path):
                async with aopen(file_path, 'rb') as f:
                    content = await f.read()
                    data.add_field(
                        'files',
                        content,
                        filename=os.path.basename(file_path)
                    )

        # Forward the request to the main API
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{MAIN_API_URL}/", data=data) as response:
                response_json = await response.json()
                # Fix base64 image data if present
                if 'temp_line_chart' in response_json:
                    if not response_json['temp_line_chart'].startswith('data:image/png;base64,'):
                        response_json['temp_line_chart'] = 'data:image/png;base64,' + response_json['temp_line_chart']
                if 'precip_histogram' in response_json:
                    if not response_json['precip_histogram'].startswith('data:image/png;base64,'):
                        response_json['precip_histogram'] = 'data:image/png;base64,' + response_json['precip_histogram']
                return response_json
                return await response.json()

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(proxy_app, host="127.0.0.1", port=8001)  # Run on a different port

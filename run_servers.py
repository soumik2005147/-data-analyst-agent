import subprocess
import sys
import time

def run_servers():
    try:
        # Start the main API
        main_api = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        print("Started main API on port 8000")
        
        # Wait a bit for the main API to start
        time.sleep(2)
        
        # Start the proxy
        proxy = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.proxy:proxy_app", "--host", "127.0.0.1", "--port", "8001"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        print("Started proxy on port 8001")
        
        # Print any output from the servers
        while True:
            main_out = main_api.stdout.readline()
            if main_out:
                print("Main API:", main_out.strip())
            proxy_out = proxy.stdout.readline()
            if proxy_out:
                print("Proxy:", proxy_out.strip())
        
        # Wait for keyboard interrupt
        main_api.wait()
        proxy.wait()
        
    except KeyboardInterrupt:
        print("\nShutting down servers...")
        main_api.terminate()
        proxy.terminate()
        main_api.wait()
        proxy.wait()
        print("Servers stopped")

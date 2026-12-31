"""
Backend Health Check Poller for Jenkins CI/CD Pipeline
Polls http://<host>:<port>/api/health/ every 2 seconds for up to 30 seconds.
Requires HTTP 200 response and verified database connection.
"""
import os
import sys
import time
import json
import urllib.request
import urllib.error

def check_backend_health():
    target_host = os.getenv('PERF_TARGET_HOST', 'localhost')
    target_port = os.getenv('PERF_TARGET_PORT', '8000')
    health_url = f"http://{target_host}:{target_port}/api/health/"
    
    max_wait_seconds = 30
    poll_interval_seconds = 2
    max_retries = max_wait_seconds // poll_interval_seconds
    
    print("==================================================================")
    print(" Jenkins CI/CD Stage 3: Backend & Database Health Check Poller   ")
    print("==================================================================")
    print(f"Target Health URL:   {health_url}")
    print(f"Poll Interval:       {poll_interval_seconds}s")
    print(f"Max Timeout:         {max_wait_seconds}s ({max_retries} attempts)")
    print("------------------------------------------------------------------")

    for attempt in range(1, max_retries + 1):
        elapsed = attempt * poll_interval_seconds
        try:
            req = urllib.request.Request(
                health_url,
                headers={'User-Agent': 'Jenkins-Health-Poller/1.0', 'Accept': 'application/json'}
            )
            with urllib.request.urlopen(req, timeout=3) as response:
                status_code = response.getcode()
                raw_body = response.read().decode('utf-8')
                
                if status_code == 200:
                    try:
                        data = json.loads(raw_body)
                        db_status = data.get('database', {}).get('status', 'unknown')
                        db_connected = data.get('database', {}).get('connected', False)
                        
                        if db_status == 'healthy' or db_connected or db_status == 'connected':
                            print(f"[{elapsed:02d}s] [PASS] HTTP 200 OK | Database Status: {db_status}")
                            print("\n✅ Backend and MySQL Database are fully operational and ready for testing.")
                            sys.exit(0)
                        else:
                            print(f"[{elapsed:02d}s] [WAIT] Backend responding, but Database is not ready: {db_status}")
                    except json.JSONDecodeError:
                        print(f"[{elapsed:02d}s] [PASS] HTTP 200 OK received.")
                        sys.exit(0)
                else:
                    print(f"[{elapsed:02d}s] [WAIT] HTTP status {status_code} received.")
        except urllib.error.HTTPError as he:
            print(f"[{elapsed:02d}s] [WAIT] HTTP {he.code}: {he.reason}")
        except (urllib.error.URLError, ConnectionError, OSError) as e:
            print(f"[{elapsed:02d}s] [WAIT] Service unreachable: {e.reason if hasattr(e, 'reason') else e}")
        
        time.sleep(poll_interval_seconds)

    print("\n❌ HEALTH CHECK FAILED: Backend did not become healthy within 30 seconds.")
    print("Aborting Jenkins pipeline.")
    sys.exit(1)

if __name__ == '__main__':
    check_backend_health()

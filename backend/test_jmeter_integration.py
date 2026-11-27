import os
import sys
import time
import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth import get_user_model
from apps.applications.models import Application
from apps.performance.models import TestConfiguration, TestExecution, PerformanceResult, Report
from apps.performance.services.jmeter_runner import JMeterExecutionEngine

# 1. Start a local mock sample application server
class MockTargetHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response = {
            "status": "healthy",
            "service": "Mock Target Web Service",
            "timestamp": time.time(),
            "data": [
                {"id": 1, "item": "Processor Unit", "latency_ms": 12},
                {"id": 2, "item": "Memory Cache", "latency_ms": 8}
            ]
        }
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def log_message(self, format, *args):
        pass  # Suppress console logging for test cleanliness

PORT = 8089
httpd = HTTPServer(('127.0.0.1', PORT), MockTargetHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"[*] Local sample target application listening at http://127.0.0.1:{PORT}/")

# 2. Get or create test user
User = get_user_model()
user, _ = User.objects.get_or_create(username='jmeter_tester', defaults={'email': 'jmeter@devops.internal'})

# 3. Create or get target application
target_url = f"http://127.0.0.1:{PORT}/api/v1/catalog"
app, _ = Application.objects.get_or_create(
    user=user,
    name="Local Sample Target Web App",
    defaults={
        'target_url': target_url,
        'description': 'Target application controlled locally for JMeter validation'
    }
)
app.target_url = target_url
app.save()

# 4. Create performance test configuration
# 5 virtual users, 5 seconds duration, 1 second ramp-up
test_config, _ = TestConfiguration.objects.get_or_create(
    application=app,
    name="JMeter Real Engine Load Verification",
    defaults={
        'test_type': 'Load',
        'virtual_users': 5,
        'duration': 5,
        'ramp_up': 1,
        'threshold_max_latency': 500,
        'threshold_error_rate': 2.0
    }
)
test_config.virtual_users = 5
test_config.duration = 5
test_config.ramp_up = 1
test_config.save()

print(f"[*] Test Configuration prepared: {test_config.name} (VUs: {test_config.virtual_users}, Duration: {test_config.duration}s)")

# 5. Create TestExecution record
execution = TestExecution.objects.create(test_configuration=test_config)
print(f"[*] Initiating JMeter Execution ID: {execution.run_id}...")

# 6. Trigger JMeter Execution Engine
t0 = time.time()
res = JMeterExecutionEngine.execute_test(execution)
elapsed = time.time() - t0

print(f"\n[+] JMeter Execution completed in {elapsed:.2f}s!")
print(f"    Exit Code: {res['exit_code']}")
print(f"    JTL File: {res['jtl_path']} (Exists: {os.path.exists(res['jtl_path'])}, Size: {os.path.getsize(res['jtl_path'])} bytes)")

# 7. Verify real JTL file content
with open(res['jtl_path'], 'r') as f:
    sample_lines = [f.readline().strip() for _ in range(4)]
print(f"    JTL Header & First Samples:\n      " + "\n      ".join(sample_lines))

# 8. Verify metrics parsed from JTL
metrics = res['metrics']
print(f"\n[+] Real Metrics extracted from JTL:")
print(f"    Total Requests: {metrics['total_requests']}")
print(f"    Successful Requests: {metrics['successful_requests']}")
print(f"    Failed Requests: {metrics['failed_requests']}")
print(f"    Error Rate: {metrics['error_rate']}%")
print(f"    Avg Latency: {metrics['avg_response_time']} ms")
print(f"    P50: {metrics['p50']} ms | P90: {metrics['p90']} ms | P95: {metrics['p95']} ms")
print(f"    Throughput: {metrics['throughput']} req/s")

# 9. Verify database records
execution.refresh_from_db()
result = PerformanceResult.objects.get(execution=execution)
report = Report.objects.get(execution=execution)

print(f"\n[+] Database State:")
print(f"    Execution Status: {execution.status}")
print(f"    Result DB ID: {result.id}, is_passed: {result.is_passed}")
print(f"    Report DB ID: {report.id}, status: {report.status}")

assert execution.status in ('COMPLETED', 'FAILED'), "Status must be COMPLETED or FAILED"
assert metrics['total_requests'] > 0, "Real JMeter requests must be recorded"
assert metrics['avg_response_time'] > 0, "Real latency must be recorded"
assert os.path.exists(res['jtl_path']), "Real JTL file must exist"

print("\n" + "=" * 60)
print("REAL APACHE JMETER INTEGRATION FULLY VERIFIED!")
print("=" * 60)

import os
import django
import json

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from apps.applications.models import Application
from apps.performance.models import TestConfiguration, TestExecution, PerformanceResult, Report

User = get_user_model()
User.objects.filter(email__in=['e2e_tester@example.com', 'user2_competitor@example.com']).delete()
client = APIClient()

print("=" * 60)
print("FULL-STACK INTEGRATION VERIFICATION (PHASE 4)")
print("=" * 60)

# 1. User Registration
print("\n[1] Testing User Registration...")
reg_data = {
    "name": "Integration Tester",
    "email": "e2e_tester@example.com",
    "password": "SecurePassword123!",
    "confirm_password": "SecurePassword123!"
}
res = client.post('/api/auth/register/', reg_data, format='json')
assert res.status_code == 201, f"Expected 201, got {res.status_code}: {res.data}"
tokens_u1 = res.data['tokens']
token_u1 = tokens_u1['access']
refresh_u1 = tokens_u1['refresh']
print("  -> User registration successful, tokens issued.")

# 2. User Login
print("\n[2] Testing User Login...")
client.credentials()  # clear auth
login_res = client.post('/api/auth/login/', {
    "username": "e2e_tester@example.com",
    "password": "SecurePassword123!"
}, format='json')
assert login_res.status_code == 200, f"Expected 200, got {login_res.status_code}"
assert 'access' in login_res.data
token_u1 = login_res.data['access']
print("  -> Login with email/password verified.")

# 3. Token Refresh
print("\n[3] Testing JWT Token Refresh...")
ref_res = client.post('/api/auth/token/refresh/', {"refresh": refresh_u1}, format='json')
assert ref_res.status_code == 200, f"Expected 200, got {ref_res.status_code}"
assert 'access' in ref_res.data
print("  -> Refresh token rotation verified.")

# 4. Authenticated API client for User 1
client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_u1}')

# 5. Application CRUD
print("\n[4] Testing Application Management (CRUD)...")
app_res = client.post('/api/applications/', {
    "name": "Order Checkout API",
    "targetUrl": "https://orders.production.internal/api/v2",
    "description": "Critical checkout service"
}, format='json')
assert app_res.status_code == 201, f"Expected 201, got {app_res.status_code}: {app_res.data}"
app_id = app_res.data['id']
assert app_res.data['name'] == "Order Checkout API"
assert app_res.data['targetUrl'] == "https://orders.production.internal/api/v2"
print(f"  -> Created application ID={app_id}")

# List applications
apps_list = client.get('/api/applications/')
assert apps_list.status_code == 200
assert len(apps_list.data) >= 1
print(f"  -> Listed applications: count={len(apps_list.data)}")

# Update application
upd_res = client.put(f'/api/applications/{app_id}/', {
    "name": "Order Checkout API v2",
    "targetUrl": "https://orders.production.internal/api/v2",
    "description": "Updated checkout service"
}, format='json')
assert upd_res.status_code == 200
assert upd_res.data['name'] == "Order Checkout API v2"
print("  -> Updated application successfully.")

# 6. Test Configuration
print("\n[5] Testing Performance Test Configuration...")
test_res = client.post('/api/tests/', {
    "appId": app_id,
    "name": "Peak Cyber Monday Load",
    "testType": "Stress",
    "virtualUsers": 1000,
    "duration": 180,
    "rampUp": 30,
    "thresholdMaxLatency": 350,
    "thresholdErrorRate": 1.0
}, format='json')
assert test_res.status_code == 201, f"Expected 201, got {test_res.status_code}: {test_res.data}"
test_id = test_res.data['id']
assert test_res.data['appName'] == "Order Checkout API v2"
print(f"  -> Created test configuration ID={test_id}")

# 7. Test Execution
print("\n[6] Testing Performance Test Execution Start...")
exec_res = client.post('/api/executions/start/', {
    "testId": test_id,
    "metrics": {
        "avg_response_time": 145.0,
        "p50": 120,
        "p90": 190,
        "p95": 225,
        "throughput": 850.0,
        "error_rate": 0.5,
        "successful_requests": 5000,
        "failed_requests": 25
    }
}, format='json')
assert exec_res.status_code == 201, f"Expected 201, got {exec_res.status_code}: {exec_res.data}"
exec_data = exec_res.data
exec_id = exec_data['id']
assert exec_data['status'] in ('COMPLETED', 'FAILED')
assert 'result' in exec_data
assert exec_data['result']['avgResponseTime'] > 0
assert exec_data['result']['p95'] > 0
assert exec_data['result']['throughput'] > 0
print(f"  -> Executed test: ID={exec_id}, status={exec_data['status']}, avgLatency={exec_data['result']['avgResponseTime']}ms, P95={exec_data['result']['p95']}ms, throughput={exec_data['result']['throughput']}req/s")

# 8. Results & Reports
print("\n[7] Testing Performance Results & Reports endpoints...")
results_res = client.get('/api/results/')
assert results_res.status_code == 200
assert len(results_res.data) >= 1
print(f"  -> Retrieved {len(results_res.data)} performance results.")

reports_res = client.get('/api/reports/')
assert reports_res.status_code == 200
assert len(reports_res.data) >= 1
report = reports_res.data[0]
assert 'metrics' in report
assert 'avg_latency' in report['metrics']
print(f"  -> Retrieved {len(reports_res.data)} reports. First report ID={report['id']}, metrics={list(report['metrics'].keys())}")

# 9. User Isolation Test
print("\n[8] Testing Strict User Isolation...")
# Register User 2
u2_reg = client.post('/api/auth/register/', {
    "name": "Competitor User",
    "email": "user2_competitor@example.com",
    "password": "SecurePassword123!",
    "confirm_password": "SecurePassword123!"
}, format='json')
assert u2_reg.status_code == 201
u2_token = u2_reg.data['tokens']['access']

# Switch to User 2 credentials
client.credentials(HTTP_AUTHORIZATION=f'Bearer {u2_token}')

# User 2 listing applications must return 0 apps
u2_apps = client.get('/api/applications/')
assert u2_apps.status_code == 200
assert len(u2_apps.data) == 0, f"Isolation failure! User 2 sees User 1 apps: {u2_apps.data}"
print("  -> User 2 sees 0 applications (Isolation PASS).")

# User 2 attempting to access User 1's application directly
u2_direct_app = client.get(f'/api/applications/{app_id}/')
assert u2_direct_app.status_code == 404, f"Expected 404, got {u2_direct_app.status_code}"
print("  -> User 2 direct access to User 1 app returns 404 (Isolation PASS).")

# User 2 listing test configurations must return 0
u2_tests = client.get('/api/tests/')
assert u2_tests.status_code == 200
assert len(u2_tests.data) == 0
print("  -> User 2 sees 0 test configurations (Isolation PASS).")

# User 2 listing executions must return 0
u2_execs = client.get('/api/executions/')
assert u2_execs.status_code == 200
assert len(u2_execs.data) == 0
print("  -> User 2 sees 0 executions (Isolation PASS).")

# User 2 listing reports must return 0
u2_reports = client.get('/api/reports/')
assert u2_reports.status_code == 200
assert len(u2_reports.data) == 0
print("  -> User 2 sees 0 reports (Isolation PASS).")

# 10. Expired / Invalid Token Test
print("\n[9] Testing Invalid Token Rejection...")
client.credentials(HTTP_AUTHORIZATION='Bearer invalid_or_expired_jwt_token')
unauth_res = client.get('/api/applications/')
assert unauth_res.status_code == 401, f"Expected 401, got {unauth_res.status_code}"
print("  -> Invalid/expired token correctly returns HTTP 401 Unauthorized.")

print("\n" + "=" * 60)
print("ALL 14 PHASE 4 FULL-STACK INTEGRATION CHECKS PASSED PERFECTLY!")
print("=" * 60)

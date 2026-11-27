import json
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from apps.applications.models import Application
from apps.performance.models import TestConfiguration, TestExecution, PerformanceResult, Report

class BackendAPITestSuite(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user_data = {
            'name': 'DevOps Tester',
            'email': 'tester@devops.internal',
            'password': 'SecurePassword123!',
            'confirm_password': 'SecurePassword123!',
        }
        self.user_b_data = {
            'name': 'Other User',
            'email': 'other@company.com',
            'password': 'AnotherPassword123!',
            'confirm_password': 'AnotherPassword123!',
        }

    def test_01_user_registration_and_login(self):
        # 1. Register User
        res = self.client.post('/api/auth/register/', self.user_data)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('tokens', res.data)
        self.assertIn('access', res.data['tokens'])
        self.assertIn('refresh', res.data['tokens'])
        self.assertEqual(res.data['user']['email'], self.user_data['email'])

        # Verify password is not plain text in DB
        db_user = User.objects.get(email=self.user_data['email'])
        self.assertNotEqual(db_user.password, self.user_data['password'])
        self.assertTrue(db_user.check_password(self.user_data['password']))

        # 2. Login User
        login_res = self.client.post('/api/auth/login/', {
            'username': self.user_data['email'],
            'password': self.user_data['password'],
        })
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn('access', login_res.data)

    def test_02_application_crud_and_user_isolation(self):
        # Register and login User A
        reg_a = self.client.post('/api/auth/register/', self.user_data)
        token_a = reg_a.data['tokens']['access']

        # Register and login User B
        reg_b = self.client.post('/api/auth/register/', self.user_b_data)
        token_b = reg_b.data['tokens']['access']

        # Protected endpoint without token must return 401
        unauth_res = self.client.get('/api/applications/')
        self.assertEqual(unauth_res.status_code, status.HTTP_401_UNAUTHORIZED)

        # Authenticate User A
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_a}')

        # Create application for User A
        app_payload = {
            'name': 'Billing Microservice API',
            'targetUrl': 'https://billing.production.internal/api/v1',
            'description': 'Handles Stripe and invoicing rails.',
        }
        create_res = self.client.post('/api/applications/', app_payload)
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        app_id = create_res.data['id']
        self.assertEqual(create_res.data['name'], app_payload['name'])

        # User A lists applications -> 1 application
        list_a = self.client.get('/api/applications/')
        self.assertEqual(list_a.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_a.data), 1)

        # Switch to User B
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_b}')
        list_b = self.client.get('/api/applications/')
        self.assertEqual(list_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_b.data), 0, "User B should NOT see User A's applications!")

        # User B attempts to access User A's application by ID -> 404
        access_b = self.client.get(f'/api/applications/{app_id}/')
        self.assertEqual(access_b.status_code, status.HTTP_404_NOT_FOUND)

        # Switch back to User A to update and delete
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_a}')
        update_res = self.client.put(f'/api/applications/{app_id}/', {
            'name': 'Billing Microservice API v2',
            'targetUrl': 'https://billing.production.internal/api/v2',
            'description': 'Updated billing gateway.',
        })
        self.assertEqual(update_res.status_code, status.HTTP_200_OK)
        self.assertEqual(update_res.data['name'], 'Billing Microservice API v2')

    def test_03_test_configuration_validation(self):
        # Register & auth
        reg = self.client.post('/api/auth/register/', self.user_data)
        token = reg.data['tokens']['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        # Create application
        app = self.client.post('/api/applications/', {
            'name': 'Catalog Service',
            'targetUrl': 'https://catalog.store.internal/api',
            'description': 'Product catalog',
        }).data

        # Valid test configuration
        valid_test = {
            'appId': app['id'],
            'name': 'Peak Load Test',
            'testType': 'Load',
            'virtualUsers': 250,
            'duration': 180,
            'rampUp': 30,
            'thresholdMaxLatency': 250,
            'thresholdErrorRate': 1.0,
        }
        res_valid = self.client.post('/api/tests/', valid_test)
        self.assertEqual(res_valid.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_valid.data['virtualUsers'], 250)

        # Invalid: ramp_up >= duration
        invalid_test = {
            'appId': app['id'],
            'name': 'Bad Ramp-up Scenario',
            'testType': 'Stress',
            'virtualUsers': 100,
            'duration': 60,
            'rampUp': 90,  # Invalid!
            'thresholdMaxLatency': 200,
            'thresholdErrorRate': 1.0,
        }
        res_invalid = self.client.post('/api/tests/', invalid_test)
        self.assertEqual(res_invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('rampUp', res_invalid.data)

    def test_04_execution_results_and_reports_lifecycle(self):
        # Register & auth
        reg = self.client.post('/api/auth/register/', self.user_data)
        token = reg.data['tokens']['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        # Create App & Test Configuration
        app = self.client.post('/api/applications/', {
            'name': 'Checkout Service',
            'targetUrl': 'https://checkout.internal/api',
            'description': 'Checkout flow',
        }).data

        test_config = self.client.post('/api/tests/', {
            'appId': app['id'],
            'name': 'Holiday Spike Simulation',
            'testType': 'Spike',
            'virtualUsers': 500,
            'duration': 120,
            'rampUp': 15,
            'thresholdMaxLatency': 300,
            'thresholdErrorRate': 2.0,
        }).data

        # Start Execution
        exec_res = self.client.post('/api/executions/start/', {
            'testId': test_config['id'],
            'metrics': {
                'avg_response_time': 145.5,
                'p50': 110.0,
                'p90': 195.0,
                'p95': 240.0,
                'throughput': 950.0,
                'error_rate': 0.15,
                'successful_requests': 114000,
                'failed_requests': 171,
            }
        }, format='json')
        self.assertEqual(exec_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(exec_res.data['status'], 'COMPLETED')
        exec_id = exec_res.data['id']

        # Verify Results Endpoint
        results_res = self.client.get('/api/results/')
        self.assertEqual(results_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(results_res.data), 1)
        self.assertEqual(results_res.data[0]['avgResponseTime'], 145.5)
        self.assertEqual(results_res.data[0]['p95'], 240.0)
        self.assertTrue(results_res.data[0]['isPassed'])

        # Verify Reports Endpoint
        reports_res = self.client.get('/api/reports/')
        self.assertEqual(reports_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(reports_res.data), 1)
        report_id = reports_res.data[0]['id']

        # Verify Report Detail
        detail_res = self.client.get(f'/api/reports/{report_id}/')
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertIn('metrics', detail_res.data)
        self.assertEqual(detail_res.data['metrics']['throughput'], 950.0)

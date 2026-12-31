"""
Phase 5 Integration Tests for Frontend-Backend Contract Enhancements
Automated Performance Testing Framework
"""

import tempfile
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient

from apps.applications.models import Application
from apps.performance.models import TestConfiguration, TestExecution, Report
from apps.performance.services.unified_execution_service import UnifiedExecutionService


class Phase5IntegrationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='phase5@devops.internal',
            email='phase5@devops.internal',
            password='Password123!'
        )
        self.other_user = User.objects.create_user(
            username='other5@devops.internal',
            email='other5@devops.internal',
            password='Password123!'
        )
        self.client.force_authenticate(user=self.user)

        self.app = Application.objects.create(
            user=self.user,
            name='Sample Target Service',
            target_url='http://127.0.0.1:8000/api/sample-target/'
        )
        self.config = TestConfiguration.objects.create(
            application=self.app,
            name='Phase 5 Baseline Load',
            target_endpoint='/api/sample-target/',
            test_type='Load',
            virtual_users=10,
            duration=10,
            ramp_up=2,
            threshold_avg_latency=500.0,
            threshold_p95_latency=800.0,
            threshold_error_rate=1.0,
            threshold_min_throughput=1.0,
        )

    def test_01_dashboard_summary_returns_phase5_kpis_and_trends(self):
        """GET /api/dashboard/summary/ returns KPIs, health distribution, and chronological trends."""
        exec_healthy = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED',
            execution_source='MANUAL_UI'
        )
        UnifiedExecutionService.process_in_memory_metrics(exec_healthy, {
            'total_requests': 100,
            'successful_requests': 100,
            'failed_requests': 0,
            'avg_response_time': 45.0,
            'min_response_time': 10.0,
            'max_response_time': 95.0,
            'p50': 40.0,
            'p90': 70.0,
            'p95': 85.0,
            'p99': 92.0,
            'throughput': 50.0,
            'error_rate': 0.0,
        })

        exec_warn = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED',
            execution_source='JENKINS_CI'
        )
        UnifiedExecutionService.process_in_memory_metrics(exec_warn, {
            'total_requests': 100,
            'successful_requests': 100,
            'failed_requests': 0,
            'avg_response_time': 600.0,
            'min_response_time': 200.0,
            'max_response_time': 950.0,
            'p50': 580.0,
            'p90': 850.0,
            'p95': 900.0,
            'p99': 940.0,
            'throughput': 20.0,
            'error_rate': 0.0,
        })

        res = self.client.get('/api/dashboard/summary/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['totalExecutions'], 2)
        self.assertEqual(res.data['completedExecutions'], 2)
        self.assertEqual(res.data['failedExecutions'], 0)
        self.assertEqual(res.data['overallStatus'], 'WARNING')
        self.assertEqual(res.data['healthDistribution']['HEALTHY'], 1)
        self.assertEqual(res.data['healthDistribution']['WARNING'], 1)
        self.assertEqual(res.data['healthDistribution']['CRITICAL'], 0)
        self.assertEqual(len(res.data['trends']), 2)
        self.assertEqual(res.data['trends'][0]['executionSource'], 'MANUAL_UI')
        self.assertEqual(res.data['trends'][1]['executionSource'], 'JENKINS_CI')

    def test_02_execution_serializer_includes_thresholds_and_target_details(self):
        """Execution detail payload includes thresholds and target metadata for UI comparison."""
        exec_run = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED',
            execution_source='MANUAL_UI'
        )
        res = self.client.get(f'/api/executions/{exec_run.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['applicationId'], self.app.id)
        self.assertEqual(res.data['targetEndpoint'], '/api/sample-target/')
        self.assertIn('thresholds', res.data)
        self.assertEqual(res.data['thresholds']['thresholdAvgLatency'], 500.0)
        self.assertEqual(res.data['thresholds']['thresholdP95Latency'], 800.0)

    def test_03_report_jtl_access_and_ownership_enforcement(self):
        """Authorized user can download JTL if present; unauthorized user receives 404."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exec_run = TestExecution.objects.create(
                test_configuration=self.config,
                status='COMPLETED',
                execution_source='MANUAL_UI'
            )
            run_dir = Path(tmpdir) / 'storage' / 'executions' / exec_run.run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            jtl_file = run_dir / 'results.jtl'
            jtl_file.write_text('timeStamp,elapsed,success\n1700000000000,12,true\n', encoding='utf-8')

            report = Report.objects.create(
                execution=exec_run,
                metrics_summary={'metrics': {'avg_response_time': 12.0}, 'overall_status': 'HEALTHY'},
                analysis_summary={'findings': [], 'recommendations': []},
                status='COMPLETED'
            )

            with override_settings(BASE_DIR=Path(tmpdir)):
                res = self.client.get(f'/api/reports/{report.id}/')
                self.assertEqual(res.status_code, status.HTTP_200_OK)
                self.assertTrue(res.data['hasJtl'])

                jtl_res = self.client.get(f'/api/reports/{report.id}/jtl/')
                self.assertEqual(jtl_res.status_code, status.HTTP_200_OK)
                self.assertEqual(jtl_res['content-type'], 'text/csv')

                # Unauthorized user blocked
                self.client.force_authenticate(user=self.other_user)
                unauth_res = self.client.get(f'/api/reports/{report.id}/jtl/')
                self.assertEqual(unauth_res.status_code, status.HTTP_404_NOT_FOUND)

    def test_04_test_config_normalizes_uppercase_scenario(self):
        """POST /api/tests/ accepts LOAD/STRESS/SPIKE and normalizes to model choices."""
        res = self.client.post('/api/tests/', {
            'appId': self.app.id,
            'name': 'Normalized Stress Scenario',
            'targetEndpoint': 'api/sample-target/',
            'testType': 'STRESS',
            'virtualUsers': 20,
            'duration': 20,
            'rampUp': 2,
            'thresholdAvgLatency': 300.0,
            'thresholdP95Latency': 600.0,
            'thresholdErrorRate': 1.0,
            'thresholdMinThroughput': 2.0,
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['testType'], 'Stress')
        self.assertEqual(res.data['targetEndpoint'], '/api/sample-target/')
        self.assertEqual(res.data['applicationId'], self.app.id)

    def test_05_async_manual_execution_returns_202_and_pending(self):
        """POST /api/executions/start/ with asyncExecution=true returns 202 and schedules execution."""
        with patch('apps.performance.views.threading.Thread') as mock_thread:
            res = self.client.post('/api/executions/start/', {
                'testId': self.config.id,
                'asyncExecution': True,
            }, format='json')
            self.assertEqual(res.status_code, status.HTTP_202_ACCEPTED)
            self.assertEqual(res.data['status'], 'PENDING')
            self.assertEqual(res.data['executionSource'], 'MANUAL_UI')
            mock_thread.return_value.start.assert_called_once()

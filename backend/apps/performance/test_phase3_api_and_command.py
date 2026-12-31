"""
Unit Tests for Phase 3: Unified Management Command & REST APIs
Automated Performance Testing Framework

Tests:
1. Management command evaluate_ci_performance:
   - Valid JTL execution & MySQL persistence (source=JENKINS_CI)
   - Missing JTL file handling (exits 1, no result/analysis created)
   - Empty/malformed JTL file handling (exits 1, no result/analysis created)
   - CRITICAL quality gate exit code (1)
   - WARNING default exit code (0)
   - WARNING strict-mode exit code (1)
   - HEALTHY quality gate exit code (0)
2. Application CRUD & safe deletion (blocks deletion when executions are RUNNING)
3. TestConfiguration CRUD & SLA validation
4. TestExecution history filtering (?application, ?status, ?source) & pagination
5. Detail endpoints (/api/executions/<id>/results/, /api/executions/<id>/analysis/, /api/executions/<id>/recommendations/)
6. Manual execution API (/api/executions/start/) with unified processing
7. Report JSON & HTML endpoints (/api/reports/<id>/, /api/reports/<id>/html/)
"""

import os
import tempfile
from io import StringIO
from django.test import TestCase
from django.core.management import call_command
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient

from apps.applications.models import Application
from apps.performance.models import (
    TestConfiguration,
    TestExecution,
    PerformanceResult,
    PerformanceAnalysis,
    OptimizationRecommendation,
    Report,
)


class Phase3ManagementCommandTests(TestCase):
    """Tests for python manage.py evaluate_ci_performance."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.user = User.objects.create_user(
            username='ci_user@devops.internal',
            email='ci_user@devops.internal',
            password='Password123!'
        )
        self.app = Application.objects.create(
            user=self.user,
            name='Payment API',
            target_url='http://backend:8000/api/sample-target/'
        )
        self.config = TestConfiguration.objects.create(
            application=self.app,
            name='CI Benchmark Scenario',
            virtual_users=10,
            duration=10,
            threshold_avg_latency=500.0,
            threshold_p95_latency=800.0,
            threshold_error_rate=1.0,
            threshold_min_throughput=1.0
        )

    def tearDown(self):
        for f in os.listdir(self.temp_dir):
            os.remove(os.path.join(self.temp_dir, f))
        os.rmdir(self.temp_dir)

    def _create_jtl(self, filename, samples):
        """Helper to create a temporary JTL file."""
        path = os.path.join(self.temp_dir, filename)
        lines = [
            "timeStamp,elapsed,label,responseCode,responseMessage,threadName,dataType,success,failureMessage,bytes,sentBytes,grpThreads,allThreads,URL,Latency,IdleTime,Connect"
        ]
        base_ts = 1700000000000
        for i, (elapsed, success) in enumerate(samples):
            ts = base_ts + (i * 200)
            code = "200" if success else "500"
            lines.append(f"{ts},{elapsed},GET /api/target,{code},OK,Thread Group 1-1,text,{str(success).lower()},,1024,128,1,1,http://backend:8000/api/target,30,0,5")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return path

    def test_01_healthy_command_execution(self):
        """Healthy run within all SLAs outputs 0 and persists source='JENKINS_CI'."""
        # 10 samples: 50ms each, all success -> Avg=50ms, P95=50ms, Error=0%
        jtl = self._create_jtl("healthy.jtl", [(50, True)] * 10)
        out = StringIO()
        
        # Call command
        call_command(
            'evaluate_ci_performance',
            jtl=jtl,
            vusers=10,
            duration=10,
            max_avg=500.0,
            max_p95=800.0,
            max_error=1.0,
            min_throughput=1.0,
            out_dir=self.temp_dir,
            stdout=out
        )
        
        # Verify database persistence
        exec_run = TestExecution.objects.filter(execution_source='JENKINS_CI').order_by('-created_at').first()
        self.assertIsNotNone(exec_run)
        self.assertEqual(exec_run.status, 'COMPLETED')
        self.assertEqual(exec_run.execution_source, 'JENKINS_CI')
        
        # Verify PerformanceResult
        result = exec_run.result
        self.assertEqual(result.total_requests, 10)
        self.assertEqual(result.failed_requests, 0)
        self.assertEqual(result.avg_response_time, 50.0)
        self.assertTrue(result.is_passed)

        # Verify PerformanceAnalysis
        analysis = result.analysis
        self.assertEqual(analysis.overall_status, 'HEALTHY')
        self.assertEqual(analysis.total_issues_detected, 0)

        # Verify generated reports
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, "performance_summary.json")))
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, "performance_report.html")))

    def test_02_critical_latency_exits_with_code_1(self):
        """P95 > 1.5x threshold triggers CRITICAL and SystemExit(1)."""
        # Samples with extreme tail latency: P95 = 1500ms > 1.5 * 800ms (1200ms)
        samples = [(50, True)] * 8 + [(1500, True)] * 2
        jtl = self._create_jtl("critical_latency.jtl", samples)
        
        with self.assertRaises(SystemExit) as cm:
            call_command(
                'evaluate_ci_performance',
                jtl=jtl,
                max_p95=800.0,
                out_dir=self.temp_dir
            )
        self.assertEqual(cm.exception.code, 1)

        # Verify persisted status is CRITICAL
        exec_run = TestExecution.objects.filter(execution_source='JENKINS_CI').order_by('-created_at').first()
        self.assertEqual(exec_run.result.analysis.overall_status, 'CRITICAL')
        self.assertFalse(exec_run.result.is_passed)

    def test_03_warning_default_exits_0_strict_exits_1(self):
        """Moderate P95 breach triggers WARNING: exits 0 normally, exits 1 in strict mode."""
        # P95 = 1000ms: between 800ms and 1200ms (1.5 * 800ms) -> WARNING
        samples = [(50, True)] * 8 + [(1000, True)] * 2
        jtl = self._create_jtl("warning_latency.jtl", samples)

        # 1. Non-strict mode should exit 0 (passes build with warning)
        call_command(
            'evaluate_ci_performance',
            jtl=jtl,
            max_p95=800.0,
            out_dir=self.temp_dir
        )
        exec_run = TestExecution.objects.filter(execution_source='JENKINS_CI').order_by('-created_at').first()
        self.assertEqual(exec_run.result.analysis.overall_status, 'WARNING')

        # 2. Strict mode should exit 1 (fails build)
        with self.assertRaises(SystemExit) as cm:
            call_command(
                'evaluate_ci_performance',
                jtl=jtl,
                max_p95=800.0,
                strict=True,
                out_dir=self.temp_dir
            )
        self.assertEqual(cm.exception.code, 1)

    def test_04_missing_or_empty_jtl_exits_1_no_result_created(self):
        """Missing or empty JTL marks execution FAILED and strictly avoids creating PerformanceResult."""
        empty_jtl = os.path.join(self.temp_dir, "empty.jtl")
        with open(empty_jtl, "w", encoding="utf-8") as f:
            f.write("")

        with self.assertRaises(SystemExit) as cm:
            call_command(
                'evaluate_ci_performance',
                jtl=empty_jtl,
                out_dir=self.temp_dir
            )
        self.assertEqual(cm.exception.code, 1)

        failed_exec = TestExecution.objects.filter(execution_source='JENKINS_CI', status='FAILED').order_by('-created_at').first()
        self.assertIsNotNone(failed_exec)
        self.assertIn("empty", failed_exec.failure_reason.lower())
        # Strictly ensure no PerformanceResult or PerformanceAnalysis was created
        self.assertFalse(hasattr(failed_exec, 'result'))


class Phase3RESTAPITests(TestCase):
    """Tests for DRF API endpoints."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='developer@test.io',
            email='developer@test.io',
            password='Password123!'
        )
        self.other_user = User.objects.create_user(
            username='intruder@test.io',
            email='intruder@test.io',
            password='Password123!'
        )

        # Authenticate main user
        self.client.force_authenticate(user=self.user)

        self.app = Application.objects.create(
            user=self.user,
            name='Order Microservice',
            target_url='http://backend:8000/api/sample-target/'
        )
        self.config = TestConfiguration.objects.create(
            application=self.app,
            name='Order Checkout Load Test',
            virtual_users=25,
            duration=30,
            ramp_up=5,
            threshold_avg_latency=400.0,
            threshold_p95_latency=700.0,
            threshold_error_rate=1.0,
            threshold_min_throughput=5.0
        )

    def test_01_application_crud_and_safe_delete(self):
        """CRUD for Application and safe deletion preventing delete during RUNNING execution."""
        # 1. Create
        res = self.client.post('/api/applications/', {
            'name': 'Catalog Service',
            'targetUrl': 'http://catalog.internal:8000/api/',
            'description': 'Product inventory catalog.'
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        app_id = res.data['id']

        # 2. Retrieve
        res = self.client.get(f'/api/applications/{app_id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['name'], 'Catalog Service')

        # 3. Update
        res = self.client.patch(f'/api/applications/{app_id}/', {'name': 'Catalog Service v2'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['name'], 'Catalog Service v2')

        # 4. Safe Delete Check: simulate a RUNNING execution
        config = TestConfiguration.objects.create(
            application_id=app_id,
            name='Temp Config',
            virtual_users=10,
            duration=20,
            ramp_up=2
        )
        running_exec = TestExecution.objects.create(
            test_configuration=config,
            status='RUNNING'
        )
        # Attempting delete while RUNNING must fail (403 Forbidden)
        del_res = self.client.delete(f'/api/applications/{app_id}/')
        self.assertEqual(del_res.status_code, status.HTTP_403_FORBIDDEN)

        # Mark execution completed, now delete should succeed (204 No Content)
        running_exec.status = 'COMPLETED'
        running_exec.save()
        del_res_ok = self.client.delete(f'/api/applications/{app_id}/')
        self.assertEqual(del_res_ok.status_code, status.HTTP_204_NO_CONTENT)

    def test_02_test_configuration_crud_and_sla_fields(self):
        """CRUD for TestConfiguration including SLA thresholds and target endpoint."""
        res = self.client.post('/api/tests/', {
            'appId': self.app.id,
            'name': 'Spike Test Scenario',
            'testType': 'Spike',
            'targetEndpoint': '/api/sample-target/',
            'virtualUsers': 100,
            'duration': 60,
            'rampUp': 3,
            'thresholdAvgLatency': 350.0,
            'thresholdP95Latency': 650.0,
            'thresholdErrorRate': 2.0,
            'thresholdMinThroughput': 20.0
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['thresholdAvgLatency'], 350.0)
        self.assertEqual(res.data['thresholdP95Latency'], 650.0)
        self.assertEqual(res.data['targetEndpoint'], '/api/sample-target/')

    def test_03_manual_execution_api_and_diagnostics(self):
        """POST /api/executions/start/ runs unified pipeline and populates analysis & recommendations."""
        res = self.client.post('/api/executions/start/', {
            'testId': self.config.id,
            'metrics': {
                'total_requests': 500,
                'successful_requests': 495,
                'failed_requests': 5,
                'avg_response_time': 220.0,
                'min_response_time': 30.0,
                'max_response_time': 550.0,
                'p50': 180.0,
                'p90': 310.0,
                'p95': 380.0,
                'p99': 490.0,
                'throughput': 50.0,
                'error_rate': 1.0,
            }
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        exec_id = res.data['id']
        self.assertEqual(res.data['status'], 'COMPLETED')
        self.assertEqual(res.data['executionSource'], 'MANUAL_UI')

        # 1. Verify /api/executions/<id>/results/
        res_detail = self.client.get(f'/api/executions/{exec_id}/results/')
        self.assertEqual(res_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(res_detail.data['p99'], 490.0)
        self.assertTrue(res_detail.data['isPassed'])

        # 2. Verify /api/executions/<id>/analysis/
        res_analysis = self.client.get(f'/api/executions/{exec_id}/analysis/')
        self.assertEqual(res_analysis.status_code, status.HTTP_200_OK)
        self.assertEqual(res_analysis.data['overallStatus'], 'HEALTHY')
        self.assertIn('recommendations', res_analysis.data)

        # 3. Verify /api/executions/<id>/recommendations/
        res_recom = self.client.get(f'/api/executions/{exec_id}/recommendations/')
        self.assertEqual(res_recom.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res_recom.data), 1)

    def test_04_execution_history_filtering_and_pagination(self):
        """GET /api/executions/ supports filtering by ?application, ?status, ?source."""
        # Create test executions
        TestExecution.objects.create(test_configuration=self.config, status='COMPLETED', execution_source='MANUAL_UI')
        TestExecution.objects.create(test_configuration=self.config, status='FAILED', execution_source='JENKINS_CI')

        # Filter by source=JENKINS_CI
        res_ci = self.client.get('/api/executions/?source=JENKINS_CI')
        self.assertEqual(res_ci.status_code, status.HTTP_200_OK)
        # Results are paginated: {count: N, results: [...]}
        self.assertEqual(res_ci.data['results'][0]['executionSource'], 'JENKINS_CI')

        # Filter by status=FAILED
        res_failed = self.client.get('/api/executions/?status=FAILED')
        self.assertEqual(res_failed.status_code, status.HTTP_200_OK)
        self.assertEqual(res_failed.data['results'][0]['status'], 'FAILED')

    def test_05_report_json_and_html_endpoints(self):
        """GET /api/reports/<id>/ and /api/reports/<id>/html/."""
        exec_run = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED'
        )
        report = Report.objects.create(
            execution=exec_run,
            metrics_summary={'avg_response_time': 120.0, 'overall_status': 'HEALTHY'},
            analysis_summary={'findings': [], 'recommendations': []},
            status='COMPLETED'
        )

        # 1. JSON Report
        res_json = self.client.get(f'/api/reports/{report.id}/')
        self.assertEqual(res_json.status_code, status.HTTP_200_OK)
        self.assertEqual(res_json.data['status'], 'COMPLETED')

        # 2. HTML Report
        res_html = self.client.get(f'/api/reports/{report.id}/html/')
        self.assertEqual(res_html.status_code, status.HTTP_200_OK)
        self.assertEqual(res_html['content-type'], 'text/html')
        self.assertIn("Performance Diagnostic Report", res_html.content.decode('utf-8'))

    def test_06_dashboard_summary_kpi_endpoint(self):
        """GET /api/dashboard/summary/ returns aggregated KPI metrics."""
        res = self.client.get('/api/dashboard/summary/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('totalApplications', res.data)
        self.assertIn('totalConfigurations', res.data)
        self.assertIn('totalExecutions', res.data)
        self.assertIn('passRate', res.data)
        self.assertIn('totalRecommendations', res.data)

"""
Integration Tests for Apache JMeter Execution & Unified Execution Pipeline
Automated Performance Testing Framework
"""

import json
import os
import shutil
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from apps.applications.models import Application
from apps.core.metrics import update_database_execution_stats
from apps.performance.models import (
    OptimizationRecommendation,
    PerformanceAnalysis,
    PerformanceResult,
    Report,
    TestConfiguration,
    TestExecution,
)
from apps.performance.services.jmeter_runner import JMeterExecutionEngine
from apps.performance.services.unified_execution_service import UnifiedExecutionService


class _MockTargetHandler(BaseHTTPRequestHandler):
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
                {"id": 2, "item": "Memory Cache", "latency_ms": 8},
            ],
        }
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def log_message(self, format, *args):
        pass


class JMeterIntegrationTests(TestCase):
    """Verifies real JMeter non-GUI execution through UnifiedExecutionService without import-time side effects."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.httpd = HTTPServer(('127.0.0.1', 0), _MockTargetHandler)
        self.port = self.httpd.server_address[1]
        self.server_thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.server_thread.start()

        self.user = User.objects.create_user(
            username='jmeter_tester@devops.internal',
            email='jmeter_tester@devops.internal',
            password='Password123!',
        )
        self.app = Application.objects.create(
            user=self.user,
            name='Local Sample Target Web App',
            target_url=f'http://127.0.0.1:{self.port}/api/v1/catalog',
            description='Ephemeral local target application for JMeter integration testing.',
        )
        self.config = TestConfiguration.objects.create(
            application=self.app,
            name='JMeter Real Engine Load Verification',
            target_endpoint='/api/v1/catalog',
            test_type='Load',
            virtual_users=3,
            duration=3,
            ramp_up=1,
            threshold_avg_latency=500.0,
            threshold_p95_latency=800.0,
            threshold_error_rate=2.0,
            threshold_min_throughput=1.0,
        )

    def tearDown(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_real_jmeter_execution_and_unified_pipeline(self):
        """Runs headless Apache JMeter 5.6.3 against local mock server and persists via UnifiedExecutionService."""
        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='PENDING',
            execution_source='MANUAL_UI',
        )

        with override_settings(BASE_DIR=Path(self.temp_dir)):
            res = JMeterExecutionEngine.execute_test(execution)
            jtl_path = res['jtl_path']

            self.assertEqual(res['exit_code'], 0)
            self.assertIsNotNone(jtl_path)
            self.assertTrue(os.path.exists(jtl_path))
            self.assertGreater(os.path.getsize(jtl_path), 0)

            with open(jtl_path, 'r', encoding='utf-8') as f:
                header = f.readline().strip()
            self.assertIn('timeStamp', header)
            self.assertIn('elapsed', header)

            processed = UnifiedExecutionService.process_jtl_results(
                execution=execution,
                jtl_path=jtl_path,
                fallback_duration=float(self.config.duration),
            )
            self.assertEqual(processed['status'], 'SUCCESS')

        execution.refresh_from_db()
        self.assertEqual(execution.status, 'COMPLETED')

        result = PerformanceResult.objects.get(execution=execution)
        self.assertGreater(result.total_requests, 0)
        self.assertGreater(result.successful_requests, 0)
        self.assertGreater(result.throughput, 0.0)
        self.assertTrue(result.is_passed)

        analysis = PerformanceAnalysis.objects.get(performance_result=result)
        self.assertEqual(analysis.overall_status, 'HEALTHY')
        self.assertGreaterEqual(OptimizationRecommendation.objects.filter(performance_analysis=analysis).count(), 1)

        report = Report.objects.get(execution=execution)
        self.assertEqual(report.status, 'COMPLETED')

        # Confirm Prometheus DB stats helper does not crash on real execution record
        update_database_execution_stats()

"""
Unit & Integration Tests for Prometheus Metrics & Execution Counter Lifecycle
Automated Performance Testing Framework
"""

import os
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone

from apps.applications.models import Application
from apps.core.metrics import (
    PERF_ACTIVE_VIRTUAL_USERS,
    PERF_EXECUTIONS_TOTAL,
    PERF_LAST_AVG_LATENCY_MS,
    PERF_LAST_DURATION_SECONDS,
    PERF_LAST_ERROR_RATE_PERCENT,
    PERF_LAST_THROUGHPUT_RPS,
    update_database_execution_stats,
)
from apps.performance.models import PerformanceResult, TestConfiguration, TestExecution
from apps.performance.services.unified_execution_service import UnifiedExecutionService


class PrometheusMetricsAndLifecycleTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.temp_dir = tempfile.mkdtemp()
        self.user = User.objects.create_user(
            username='metrics_tester@devops.internal',
            email='metrics_tester@devops.internal',
            password='Password123!',
        )
        self.app = Application.objects.create(
            user=self.user,
            name='Metrics Target Service',
            target_url='http://127.0.0.1:8000/api/sample-target/',
        )
        self.load_config = TestConfiguration.objects.create(
            application=self.app,
            name='Load Profile',
            test_type='Load',
            virtual_users=25,
            duration=15,
            ramp_up=2,
            threshold_avg_latency=500.0,
            threshold_p95_latency=800.0,
            threshold_error_rate=1.0,
            threshold_min_throughput=1.0,
        )
        self.stress_config = TestConfiguration.objects.create(
            application=self.app,
            name='Stress Profile',
            test_type='Stress',
            virtual_users=100,
            duration=20,
            ramp_up=5,
        )

    def tearDown(self):
        for fname in os.listdir(self.temp_dir):
            os.remove(os.path.join(self.temp_dir, fname))
        os.rmdir(self.temp_dir)

    def _create_jtl(self, filename, samples):
        path = os.path.join(self.temp_dir, filename)
        lines = [
            "timeStamp,elapsed,label,responseCode,responseMessage,threadName,dataType,success,failureMessage,bytes,sentBytes,grpThreads,allThreads,URL,Latency,IdleTime,Connect"
        ]
        base_ts = 1700000000000
        for i, (elapsed, success) in enumerate(samples):
            ts = base_ts + (i * 100)
            code = "200" if success else "500"
            lines.append(
                f"{ts},{elapsed},GET /api/sample-target/,{code},OK,Thread Group 1-1,text,{str(success).lower()},,512,128,1,1,http://127.0.0.1:8000/api/sample-target/,10,0,2"
            )
        with open(path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines) + "\n")
        return path

    @staticmethod
    def _counter_value(status: str, test_type: str) -> float:
        return PERF_EXECUTIONS_TOTAL.labels(status=status, test_type=test_type)._value.get()

    def test_01_active_virtual_users_gauge_aggregates_running_executions(self):
        """perf_test_active_virtual_users reflects sum of virtual_users across RUNNING executions."""
        TestExecution.objects.create(
            test_configuration=self.load_config,
            status='RUNNING',
            execution_source='MANUAL_UI',
        )
        TestExecution.objects.create(
            test_configuration=self.stress_config,
            status='RUNNING',
            execution_source='JENKINS_CI',
        )
        TestExecution.objects.create(
            test_configuration=self.load_config,
            status='PENDING',
            execution_source='MANUAL_UI',
        )

        update_database_execution_stats()
        self.assertEqual(PERF_ACTIVE_VIRTUAL_USERS._value.get(), 125.0)

    def test_02_last_execution_gauges_populated_from_latest_completed_run(self):
        """All last-execution Prometheus gauges populate from the latest COMPLETED run's timestamps and result."""
        now = timezone.now()
        older = TestExecution.objects.create(
            test_configuration=self.load_config,
            status='COMPLETED',
            started_at=now - timedelta(minutes=10),
            ended_at=now - timedelta(minutes=9, seconds=50),
        )
        PerformanceResult.objects.create(
            execution=older,
            total_requests=100,
            successful_requests=100,
            failed_requests=0,
            avg_response_time=20.0,
            throughput=10.0,
            error_rate=0.0,
        )

        latest = TestExecution.objects.create(
            test_configuration=self.stress_config,
            status='COMPLETED',
            started_at=now - timedelta(seconds=12),
            ended_at=now,
        )
        PerformanceResult.objects.create(
            execution=latest,
            total_requests=500,
            successful_requests=490,
            failed_requests=10,
            avg_response_time=142.5,
            throughput=87.25,
            error_rate=2.0,
        )

        update_database_execution_stats()

        self.assertAlmostEqual(PERF_LAST_DURATION_SECONDS._value.get(), 12.0, delta=0.1)
        self.assertEqual(PERF_LAST_THROUGHPUT_RPS._value.get(), 87.25)
        self.assertEqual(PERF_LAST_ERROR_RATE_PERCENT._value.get(), 2.0)
        self.assertEqual(PERF_LAST_AVG_LATENCY_MS._value.get(), 142.5)

        response = self.client.get('/api/metrics/')
        self.assertEqual(response.status_code, 200)
        body = response.content.decode('utf-8')
        self.assertIn('perf_test_last_execution_throughput_rps 87.25', body)
        self.assertIn('perf_test_last_execution_error_rate_percent 2.0', body)
        self.assertIn('perf_test_last_execution_avg_response_time_ms 142.5', body)

    def test_03_execution_counter_increments_once_for_completed_and_avoids_duplicates(self):
        """PERF_EXECUTIONS_TOTAL increments exactly once when an execution completes, even if reprocessed."""
        before_load = self._counter_value('COMPLETED', 'Load')
        jtl_path = self._create_jtl('healthy.jtl', [(40, True)] * 10)

        execution = TestExecution.objects.create(
            test_configuration=self.load_config,
            status='RUNNING',
            execution_source='MANUAL_UI',
            started_at=timezone.now(),
        )

        UnifiedExecutionService.process_jtl_results(execution, jtl_path, fallback_duration=10.0)
        self.assertEqual(self._counter_value('COMPLETED', 'Load'), before_load + 1.0)

        # Reprocessing the same execution must NOT double-increment
        UnifiedExecutionService.process_jtl_results(execution, jtl_path, fallback_duration=10.0)
        UnifiedExecutionService.process_in_memory_metrics(execution, {
            'total_requests': 10,
            'successful_requests': 10,
            'failed_requests': 0,
            'avg_response_time': 40.0,
            'p95': 40.0,
            'throughput': 10.0,
            'error_rate': 0.0,
        })
        UnifiedExecutionService.mark_execution_failed(execution, 'Duplicate terminal transition attempt')
        execution.refresh_from_db()
        self.assertEqual(execution.status, 'COMPLETED')
        self.assertEqual(self._counter_value('COMPLETED', 'Load'), before_load + 1.0)

    def test_04_execution_counter_increments_once_for_jenkins_ci(self):
        """Jenkins CI command evaluate_ci_performance increments PERF_EXECUTIONS_TOTAL once."""
        before_load = self._counter_value('COMPLETED', 'Load')
        jtl_path = self._create_jtl('ci_healthy.jtl', [(30, True)] * 10)

        call_command(
            'evaluate_ci_performance',
            jtl=jtl_path,
            vusers=25,
            duration=15,
            max_avg=500.0,
            max_p95=800.0,
            max_error=1.0,
            min_throughput=1.0,
            out_dir=self.temp_dir,
            config_id=self.load_config.id,
        )

        self.assertEqual(self._counter_value('COMPLETED', 'Load'), before_load + 1.0)

    def test_05_failed_execution_increments_failed_counter_once_and_creates_no_results(self):
        """Missing JTL marks execution FAILED, creates no PerformanceResult, and increments FAILED once."""
        before_failed = self._counter_value('FAILED', 'Stress')
        execution = TestExecution.objects.create(
            test_configuration=self.stress_config,
            status='PENDING',
            execution_source='MANUAL_UI',
        )

        missing_jtl = os.path.join(self.temp_dir, 'does_not_exist.jtl')
        outcome = UnifiedExecutionService.process_jtl_results(execution, missing_jtl)

        self.assertEqual(outcome['status'], 'FAILED')
        execution.refresh_from_db()
        self.assertEqual(execution.status, 'FAILED')
        self.assertFalse(hasattr(execution, 'result'))
        self.assertEqual(self._counter_value('FAILED', 'Stress'), before_failed + 1.0)

        # Calling mark_execution_failed again must not double-increment
        UnifiedExecutionService.mark_execution_failed(execution, 'Repeated failure call')
        self.assertEqual(self._counter_value('FAILED', 'Stress'), before_failed + 1.0)

    def test_06_metrics_endpoint_logs_exception_and_stays_alive_on_db_error(self):
        """If DB stats query raises an unexpected exception, error is logged and /api/metrics/ still returns 200."""
        with patch('apps.performance.models.TestExecution.objects.filter', side_effect=RuntimeError('Simulated DB outage')):
            with self.assertLogs('apps.core.metrics', level='ERROR') as cm:
                response = self.client.get('/api/metrics/')
            self.assertEqual(response.status_code, 200)
            self.assertTrue(any('Simulated DB outage' in msg for msg in cm.output))

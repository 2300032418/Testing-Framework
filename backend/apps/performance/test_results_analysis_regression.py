"""
Regression Test Suite for Results & Analysis Pipeline
Automated Performance Testing Framework (PerfEngine)

Verifies end-to-end consistency across:
JMeter JTL -> MetricsParser (NIST Type-7) -> PerformanceResult -> AnalysisEngine
-> RecommendationEngine -> DRF Serializers & API Views
"""

import os
import tempfile
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.applications.models import Application
from apps.performance.models import (
    OptimizationRecommendation,
    PerformanceAnalysis,
    PerformanceResult,
    TestConfiguration,
    TestExecution,
)
from apps.performance.services.analysis_engine import AnalysisEngine
from apps.performance.services.metrics_parser import MetricsParser
from apps.performance.services.recommendation_engine import RecommendationEngine
from apps.performance.services.unified_execution_service import UnifiedExecutionService


class ResultsAndAnalysisRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.temp_dir = tempfile.mkdtemp()
        self.user = User.objects.create_user(
            username='regression@perfengine.dev',
            email='regression@perfengine.dev',
            password='Password123!',
        )
        self.client.force_authenticate(user=self.user)

        self.app = Application.objects.create(
            user=self.user,
            name='Regression Target Service',
            target_url='http://127.0.0.1:8000/api/sample-target/',
        )
        self.config = TestConfiguration.objects.create(
            application=self.app,
            name='Standard SLA Profile',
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

    def tearDown(self):
        for fname in os.listdir(self.temp_dir):
            os.remove(os.path.join(self.temp_dir, fname))
        os.rmdir(self.temp_dir)

    def _write_jtl(self, filename, samples, step_ms=100):
        path = os.path.join(self.temp_dir, filename)
        lines = [
            "timeStamp,elapsed,label,responseCode,responseMessage,threadName,dataType,success,failureMessage,bytes,sentBytes,grpThreads,allThreads,URL,Latency,IdleTime,Connect"
        ]
        base_ts = 1700000000000
        for idx, (elapsed, ok) in enumerate(samples):
            ts = base_ts + idx * step_ms
            code = "200" if ok else "500"
            msg = "" if ok else "Internal Server Error"
            lines.append(
                f"{ts},{elapsed},GET /api/sample-target/,{code},OK,Thread Group 1-1,text,{str(ok).lower()},{msg},512,128,1,1,http://127.0.0.1:8000/api/sample-target/,5,0,1"
            )
        with open(path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines) + "\n")
        return path

    def test_01_healthy_execution_zero_errors_consistent_across_pipeline(self):
        """HEALTHY JTL with zero errors flows identically from parser to API response."""
        samples = [(20, True), (30, True), (40, True), (50, True), (60, True),
                   (70, True), (80, True), (90, True), (100, True), (110, True)]
        jtl_path = self._write_jtl('healthy_zero_err.jtl', samples, step_ms=200)

        parsed = MetricsParser.parse_jtl(jtl_path)
        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='RUNNING',
            execution_source='MANUAL_UI',
        )
        UnifiedExecutionService.process_jtl_results(execution, jtl_path, fallback_duration=10.0)

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data

        self.assertEqual(data['status'], 'COMPLETED')
        self.assertEqual(data['thresholds']['thresholdAvgLatency'], 500.0)
        self.assertEqual(data['thresholds']['thresholdP95Latency'], 800.0)
        self.assertEqual(data['thresholds']['thresholdP95Critical'], 1200.0)
        self.assertEqual(data['thresholds']['thresholdErrorRate'], 1.0)
        self.assertEqual(data['thresholds']['thresholdMinThroughput'], 1.0)

        result = data['result']
        self.assertEqual(result['totalRequests'], 10)
        self.assertEqual(result['successfulRequests'], 10)
        self.assertEqual(result['failedRequests'], 0)
        self.assertEqual(result['errorRate'], 0.0)
        self.assertEqual(result['avgResponseTime'], parsed['avg_response_time'])
        self.assertEqual(result['p50'], parsed['p50'])
        self.assertEqual(result['p90'], parsed['p90'])
        self.assertEqual(result['p95'], parsed['p95'])
        self.assertEqual(result['p99'], parsed['p99'])
        self.assertEqual(result['throughput'], parsed['throughput'])
        self.assertTrue(result['isPassed'])

        analysis = result['analysis']
        self.assertEqual(analysis['overallStatus'], 'HEALTHY')
        self.assertEqual(analysis['totalIssuesDetected'], 0)
        self.assertEqual(analysis['detectedIssuesSummary'][0]['rule_id'], 'R-OK-01')
        self.assertIsNone(analysis['detectedIssuesSummary'][0]['measured_value'])
        self.assertIsNone(analysis['detectedIssuesSummary'][0]['threshold_value'])

    def test_02_warning_execution_r_lat_02_and_r_lat_03(self):
        """WARNING execution triggers R-LAT-02 and R-LAT-03 with exact configured thresholds."""
        # N=10: 8 samples at 520ms, 2 samples at 950ms -> Avg=606.0ms (>500), P95=950.0ms (800 < 950 <= 1200)
        samples = [(520, True)] * 8 + [(950, True)] * 2
        jtl_path = self._write_jtl('warning.jtl', samples, step_ms=100)

        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='RUNNING',
            execution_source='MANUAL_UI',
        )
        UnifiedExecutionService.process_jtl_results(execution, jtl_path)

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        result = res.data['result']
        analysis = result['analysis']

        self.assertEqual(analysis['overallStatus'], 'WARNING')
        self.assertEqual(analysis['warningIssuesCount'], 2)
        self.assertEqual(analysis['criticalIssuesCount'], 0)

        by_rule = {f['rule_id']: f for f in analysis['detectedIssuesSummary']}
        self.assertIn('R-LAT-02', by_rule)
        self.assertIn('R-LAT-03', by_rule)

        # Verify R-LAT-02 consistency
        r_lat_02 = by_rule['R-LAT-02']
        self.assertEqual(r_lat_02['measured_value'], result['avgResponseTime'])
        self.assertEqual(r_lat_02['threshold_value'], 500.0)
        self.assertIn('606 ms', r_lat_02['mathematical_condition'])
        self.assertIn('500 ms', r_lat_02['mathematical_condition'])
        self.assertIn('606 ms', r_lat_02['rationale'])
        self.assertIn('500 ms', r_lat_02['rationale'])

        # Verify R-LAT-03 consistency
        r_lat_03 = by_rule['R-LAT-03']
        self.assertEqual(r_lat_03['measured_value'], result['p95'])
        self.assertEqual(r_lat_03['threshold_value'], 800.0)
        self.assertIn('950 ms', r_lat_03['mathematical_condition'])
        self.assertIn('1200 ms', r_lat_03['mathematical_condition'])

    def test_03_critical_execution_r_lat_01_and_gunicorn_recommendation_wording(self):
        """CRITICAL P95 > 1200ms uses identical values everywhere and spells Gunicorn accurately."""
        # N=10: avg=705.8ms (>500 -> R-LAT-02), P95=1266.0ms (>1200 -> R-LAT-01)
        samples = [(500, True)] * 7 + [(950, True), (1200, True), (1320, True)]
        jtl_path = self._write_jtl('critical_p95.jtl', samples, step_ms=100)

        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='RUNNING',
            execution_source='MANUAL_UI',
        )
        UnifiedExecutionService.process_jtl_results(execution, jtl_path)

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        result = res.data['result']
        analysis = result['analysis']

        self.assertEqual(analysis['overallStatus'], 'CRITICAL')
        self.assertFalse(result['isPassed'])

        by_rule = {f['rule_id']: f for f in analysis['detectedIssuesSummary']}
        self.assertIn('R-LAT-01', by_rule)
        r_lat_01 = by_rule['R-LAT-01']
        self.assertEqual(r_lat_01['severity'], 'CRITICAL')
        self.assertEqual(r_lat_01['measured_value'], result['p95'])
        self.assertEqual(r_lat_01['threshold_value'], 1200.0)
        self.assertIn('Critical Threshold (1200 ms = 1.5 * 800 ms)', r_lat_01['mathematical_condition'])
        self.assertIn('1200 ms', r_lat_01['rationale'])
        self.assertIn('800 ms', r_lat_01['rationale'])

        # Recommendations check: Gunicorn spelled properly & phrased as investigation area
        recs = analysis['recommendations']
        self.assertGreaterEqual(len(recs), 2)
        all_text = " ".join(
            f"{r['title']} {r['rationale']} {r['suggestedAction']} {r['expectedImpact']}"
            for r in recs
        )
        self.assertIn('Gunicorn', all_text)
        self.assertNotIn('Gunicom', all_text)
        self.assertIn('Possible Investigation Areas', all_text)

    def test_04_nonzero_errors_execution_triggers_r_err_01(self):
        """Execution with non-zero errors exceeding threshold persists exact error counts and triggers R-ERR-01."""
        samples = [(40, True)] * 8 + [(45, False), (50, False)]  # 20% error rate (> 1%)
        jtl_path = self._write_jtl('nonzero_err.jtl', samples, step_ms=100)

        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='RUNNING',
            execution_source='MANUAL_UI',
        )
        UnifiedExecutionService.process_jtl_results(execution, jtl_path)

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        result = res.data['result']
        self.assertEqual(result['totalRequests'], 10)
        self.assertEqual(result['successfulRequests'], 8)
        self.assertEqual(result['failedRequests'], 2)
        self.assertEqual(result['errorRate'], 20.0)
        self.assertFalse(result['isPassed'])

        rule_ids = [f['rule_id'] for f in result['analysis']['detectedIssuesSummary']]
        self.assertIn('R-ERR-01', rule_ids)

    def test_05_failed_execution_has_no_results_and_cleans_stale_results(self):
        """Failed executions create no PerformanceResult/Analysis and remove any stale partial result."""
        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='RUNNING',
            execution_source='MANUAL_UI',
        )
        missing_path = os.path.join(self.temp_dir, 'missing.jtl')
        outcome = UnifiedExecutionService.process_jtl_results(execution, missing_path)
        self.assertEqual(outcome['status'], 'FAILED')

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['status'], 'FAILED')
        self.assertIsNone(res.data['result'])
        self.assertFalse(PerformanceResult.objects.filter(execution=execution).exists())
        self.assertFalse(PerformanceAnalysis.objects.filter(performance_result__execution=execution).exists())
        self.assertFalse(OptimizationRecommendation.objects.filter(performance_analysis__performance_result__execution=execution).exists())

    def test_06_missing_metric_values_preserved_as_null_never_zero(self):
        """Missing metrics stay None/null across PerformanceResult, AnalysisEngine, and API JSON."""
        execution = TestExecution.objects.create(
            test_configuration=self.config,
            status='PENDING',
            execution_source='MANUAL_UI',
        )
        UnifiedExecutionService.process_in_memory_metrics(execution, {
            'total_requests': 100,
            'successful_requests': 100,
            'failed_requests': 0,
            'avg_response_time': 220.0,
            # p50, p90, p95, p99, throughput, error_rate intentionally omitted!
        })

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        result = res.data['result']

        self.assertEqual(result['avgResponseTime'], 220.0)
        self.assertIsNone(result['p50'])
        self.assertIsNone(result['p90'])
        self.assertIsNone(result['p95'])
        self.assertIsNone(result['p99'])
        self.assertIsNone(result['throughput'])
        self.assertIsNone(result['errorRate'])

        analysis = result['analysis']
        # Missing metrics must NOT evaluate as HEALTHY or silently become 0
        self.assertEqual(analysis['overallStatus'], 'WARNING')
        rule_ids = [f['rule_id'] for f in analysis['detectedIssuesSummary']]
        self.assertIn('R-DATA-01', rule_ids)
        self.assertNotIn('R-OK-01', rule_ids)

    def test_07_custom_thresholds_respected_across_config_and_overrides(self):
        """Non-default configured SLA thresholds flow truthfully into analysis and serializer."""
        custom_config = TestConfiguration.objects.create(
            application=self.app,
            name='Strict Custom SLA',
            threshold_avg_latency=150.0,
            threshold_p95_latency=300.0,
            threshold_error_rate=0.5,
            threshold_min_throughput=20.0,
        )
        execution = TestExecution.objects.create(
            test_configuration=custom_config,
            status='PENDING',
            execution_source='MANUAL_UI',
        )
        # P95=460 > 1.5 * 300 = 450ms -> CRITICAL!
        UnifiedExecutionService.process_in_memory_metrics(execution, {
            'total_requests': 200,
            'successful_requests': 200,
            'failed_requests': 0,
            'avg_response_time': 140.0,
            'min_response_time': 20.0,
            'max_response_time': 500.0,
            'p50': 120.0,
            'p90': 390.0,
            'p95': 460.0,
            'p99': 490.0,
            'throughput': 25.0,
            'error_rate': 0.0,
        })

        res = self.client.get(f'/api/executions/{execution.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['thresholds']['thresholdAvgLatency'], 150.0)
        self.assertEqual(res.data['thresholds']['thresholdP95Latency'], 300.0)
        self.assertEqual(res.data['thresholds']['thresholdP95Critical'], 450.0)
        self.assertEqual(res.data['result']['analysis']['overallStatus'], 'CRITICAL')

        r_lat_01 = next(
            f for f in res.data['result']['analysis']['detectedIssuesSummary']
            if f['rule_id'] == 'R-LAT-01'
        )
        self.assertEqual(r_lat_01['threshold_value'], 450.0)

    def test_08_serializer_rejects_zero_latency_sla_thresholds(self):
        """API rejects zero or negative SLA thresholds instead of saving invalid 0 ms configs."""
        res = self.client.post('/api/tests/', {
            'appId': self.app.id,
            'name': 'Invalid Zero P95 SLA',
            'testType': 'LOAD',
            'virtualUsers': 10,
            'duration': 15,
            'rampUp': 2,
            'thresholdAvgLatency': 500,
            'thresholdP95Latency': 0,
            'thresholdErrorRate': 1.0,
            'thresholdMinThroughput': 1.0,
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('thresholdP95Latency', res.data)

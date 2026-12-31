"""
Unit Tests for Phase 2: Core Intelligence Services
Automated Performance Testing Framework

Tests:
1. Exact NIST Type-7 percentile interpolation algorithms.
2. JTL metrics parsing, timestamp-based throughput, and success/failure partitioning.
3. Canonical Analysis Engine rules: R-LAT-01, R-LAT-03, R-LAT-02, R-ERR-01, R-TP-01, R-OK-01.
4. Overall status precedence (CRITICAL > WARNING > HEALTHY).
5. Recommendation Engine output: explainable rationales and qualitative impacts.
"""

import os
import tempfile
from django.test import TestCase
from apps.performance.services.metrics_parser import (
    calculate_nist_type7_percentile,
    MetricsParser,
)
from apps.performance.services.analysis_engine import AnalysisEngine
from apps.performance.services.recommendation_engine import RecommendationEngine


class NISTType7PercentileTests(TestCase):
    """Verifies mathematical correctness of NIST Type-7 percentile calculations."""

    def test_01_nist_type7_known_dataset(self):
        """
        Verify NIST Type-7 calculation against standard mathematical dataset:
        Samples = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100] (N=10)
        Formula: k = (N - 1) * p
        - P50: k = 9 * 0.5 = 4.5 -> 50 + 0.5 * (60 - 50) = 55.0
        - P90: k = 9 * 0.9 = 8.1 -> 90 + 0.1 * (100 - 90) = 91.0
        - P95: k = 9 * 0.95 = 8.55 -> 90 + 0.55 * (100 - 90) = 95.5
        - P99: k = 9 * 0.99 = 8.91 -> 90 + 0.91 * (100 - 90) = 99.1
        """
        samples = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]

        p50 = calculate_nist_type7_percentile(samples, 50.0)
        p90 = calculate_nist_type7_percentile(samples, 90.0)
        p95 = calculate_nist_type7_percentile(samples, 95.0)
        p99 = calculate_nist_type7_percentile(samples, 99.0)

        self.assertEqual(p50, 55.0)
        self.assertEqual(p90, 91.0)
        self.assertEqual(p95, 95.5)
        self.assertEqual(p99, 99.1)

    def test_02_single_sample_and_empty_edge_cases(self):
        """Ensure robust handling for empty lists and single-element lists."""
        self.assertEqual(calculate_nist_type7_percentile([], 95.0), 0.0)
        self.assertEqual(calculate_nist_type7_percentile([42.5], 95.0), 42.5)


class JTLMetricsParserTests(TestCase):
    """Verifies parsing of JMeter .jtl result files."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        for f in os.listdir(self.temp_dir):
            os.remove(os.path.join(self.temp_dir, f))
        os.rmdir(self.temp_dir)

    def test_01_parse_valid_jtl_file(self):
        """Parses a valid JTL file with timestamp intervals and failed/successful samples."""
        jtl_path = os.path.join(self.temp_dir, "test_valid.jtl")
        content = (
            "timeStamp,elapsed,label,responseCode,responseMessage,threadName,dataType,success,failureMessage,bytes,sentBytes,grpThreads,allThreads,URL,Latency,IdleTime,Connect\n"
            "1700000000000,40,GET /api/target,200,OK,Thread Group 1-1,text,true,,1024,128,1,1,http://backend:8000/api/target,35,0,5\n"
            "1700000001000,60,GET /api/target,200,OK,Thread Group 1-2,text,true,,1024,128,1,1,http://backend:8000/api/target,55,0,5\n"
            "1700000002000,80,GET /api/target,200,OK,Thread Group 1-3,text,true,,1024,128,1,1,http://backend:8000/api/target,75,0,5\n"
            "1700000003000,100,GET /api/target,500,Internal Error,Thread Group 1-4,text,false,Server Exception,512,128,1,1,http://backend:8000/api/target,95,0,5\n"
        )
        with open(jtl_path, "w", encoding="utf-8") as f:
            f.write(content)

        metrics = MetricsParser.parse_jtl(jtl_path)
        self.assertEqual(metrics['total_requests'], 4)
        self.assertEqual(metrics['successful_requests'], 3)
        self.assertEqual(metrics['failed_requests'], 1)
        self.assertEqual(metrics['avg_response_time'], 70.0)
        self.assertEqual(metrics['min_response_time'], 40.0)
        self.assertEqual(metrics['max_response_time'], 100.0)
        self.assertEqual(metrics['error_rate'], 25.0)
        self.assertGreater(metrics['throughput'], 0.0)

    def test_02_empty_or_missing_jtl_raises_error(self):
        """Empty or missing JTL files must raise appropriate exceptions."""
        non_existent = os.path.join(self.temp_dir, "missing.jtl")
        with self.assertRaises(FileNotFoundError):
            MetricsParser.parse_jtl(non_existent)

        empty_file = os.path.join(self.temp_dir, "empty.jtl")
        with open(empty_file, "w", encoding="utf-8") as f:
            f.write("")
        with self.assertRaises(ValueError):
            MetricsParser.parse_jtl(empty_file)


class AnalysisEngineRuleTests(TestCase):
    """Verifies all diagnostic rules and overall status precedence."""

    def setUp(self):
        self.thresholds = {
            'threshold_avg_latency': 500.0,
            'threshold_p95_latency': 800.0,
            'threshold_error_rate': 1.0,
            'threshold_min_throughput': 10.0,
        }

    def test_01_rule_r_ok_01_healthy(self):
        """All metrics within SLAs triggers R-OK-01 and HEALTHY overall status."""
        metrics = {
            'avg_response_time': 250.0,
            'p95': 600.0,
            'error_rate': 0.0,
            'throughput': 50.0,
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'HEALTHY')
        self.assertTrue(res['is_passed'])
        self.assertEqual(res['total_issues_detected'], 0)
        self.assertEqual(res['detected_issues_summary'][0]['rule_id'], 'R-OK-01')

    def test_02_rule_r_lat_03_moderate_p95_warning(self):
        """P95 between threshold and 1.5x threshold triggers R-LAT-03 and WARNING status."""
        # 800.0 < P95 (1000.0) <= 1200.0 (1.5 * 800.0)
        metrics = {
            'avg_response_time': 400.0,
            'p95': 1000.0,
            'error_rate': 0.0,
            'throughput': 20.0,
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'WARNING')
        self.assertEqual(res['warning_issues_count'], 1)
        self.assertEqual(res['critical_issues_count'], 0)
        rule_ids = [f['rule_id'] for f in res['detected_issues_summary']]
        self.assertIn('R-LAT-03', rule_ids)
        self.assertNotIn('R-LAT-01', rule_ids)

    def test_03_rule_r_lat_01_severe_p95_critical(self):
        """P95 > 1.5x threshold triggers R-LAT-01 and CRITICAL overall status."""
        # P95 (1300.0) > 1200.0 (1.5 * 800.0)
        metrics = {
            'avg_response_time': 450.0,
            'p95': 1300.0,
            'error_rate': 0.0,
            'throughput': 20.0,
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'CRITICAL')
        self.assertFalse(res['is_passed'])
        self.assertEqual(res['critical_issues_count'], 1)
        rule_ids = [f['rule_id'] for f in res['detected_issues_summary']]
        self.assertIn('R-LAT-01', rule_ids)
        self.assertNotIn('R-LAT-03', rule_ids)

    def test_04_rule_r_lat_02_average_latency_evaluated_independently(self):
        """Average latency > threshold triggers R-LAT-02 independently of P95."""
        metrics = {
            'avg_response_time': 650.0,  # > 500.0
            'p95': 700.0,                # <= 800.0 (P95 is normal)
            'error_rate': 0.0,
            'throughput': 20.0,
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'WARNING')
        rule_ids = [f['rule_id'] for f in res['detected_issues_summary']]
        self.assertIn('R-LAT-02', rule_ids)
        self.assertNotIn('R-LAT-01', rule_ids)
        self.assertNotIn('R-LAT-03', rule_ids)

    def test_05_rule_r_err_01_elevated_error_rate_critical(self):
        """Error rate > threshold triggers R-ERR-01 and CRITICAL overall status."""
        metrics = {
            'avg_response_time': 200.0,
            'p95': 350.0,
            'error_rate': 3.5,  # > 1.0%
            'throughput': 50.0,
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'CRITICAL')
        self.assertFalse(res['is_passed'])
        rule_ids = [f['rule_id'] for f in res['detected_issues_summary']]
        self.assertIn('R-ERR-01', rule_ids)

    def test_06_rule_r_tp_01_low_throughput_warning(self):
        """Throughput < threshold triggers R-TP-01 when error rate is acceptable."""
        metrics = {
            'avg_response_time': 200.0,
            'p95': 350.0,
            'error_rate': 0.2,
            'throughput': 4.5,  # < 10.0 req/s
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'WARNING')
        rule_ids = [f['rule_id'] for f in res['detected_issues_summary']]
        self.assertIn('R-TP-01', rule_ids)

    def test_07_status_precedence_critical_over_warning(self):
        """CRITICAL status takes precedence when both CRITICAL and WARNING rules fire."""
        # R-LAT-01 (CRITICAL) + R-LAT-02 (WARNING) + R-TP-01 (WARNING)
        metrics = {
            'avg_response_time': 700.0,   # > 500.0 (WARNING)
            'p95': 1500.0,                # > 1200.0 (CRITICAL)
            'error_rate': 0.0,
            'throughput': 2.0,            # < 10.0 (WARNING)
        }
        res = AnalysisEngine.evaluate(metrics, self.thresholds)
        self.assertEqual(res['overall_status'], 'CRITICAL')
        self.assertFalse(res['is_passed'])
        self.assertEqual(res['critical_issues_count'], 1)
        self.assertEqual(res['warning_issues_count'], 2)
        self.assertEqual(res['total_issues_detected'], 3)


class RecommendationEngineTests(TestCase):
    """Verifies that generated recommendations meet engineering standards."""

    def test_01_qualitative_recommendations_for_critical_latency(self):
        """R-LAT-01 generates qualitative recommendations without fake percentages."""
        analysis_result = {
            'overall_status': 'CRITICAL',
            'detected_issues_summary': [{
                'rule_id': 'R-LAT-01',
                'severity': 'CRITICAL',
                'rationale': 'Measured 95th percentile latency of 1400.0ms exceeded 1200.0ms.',
            }]
        }
        recs = RecommendationEngine.generate_recommendations(analysis_result)
        self.assertGreaterEqual(len(recs), 1)

        categories = [r['category'] for r in recs]
        self.assertIn('DATABASE', categories)

        for r in recs:
            # Must have actionable title and clear steps
            self.assertIn('title', r)
            self.assertIn('rationale', r)
            self.assertIn('suggested_action', r)
            self.assertIn('expected_impact', r)
            # Verify no unsubstantiated percentage promises like "30-50%" or "40-60%"
            self.assertNotIn('%', r['expected_impact'])

    def test_02_healthy_baseline_recommendation(self):
        """R-OK-01 generates baseline preservation recommendation."""
        analysis_result = {
            'overall_status': 'HEALTHY',
            'detected_issues_summary': [{
                'rule_id': 'R-OK-01',
                'severity': 'HEALTHY',
                'rationale': 'All performance metrics satisfied configured SLAs.',
            }]
        }
        recs = RecommendationEngine.generate_recommendations(analysis_result)
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]['category'], 'BASELINE')
        self.assertEqual(recs[0]['severity'], 'LOW')

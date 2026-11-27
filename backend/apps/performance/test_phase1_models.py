"""
Unit Tests for Phase 1: Database Models, Relationships, Constraints & Validations
Automated Performance Testing Framework
"""
from django.test import TestCase
from django.db import IntegrityError
from django.contrib.auth.models import User
from apps.applications.models import Application
from apps.performance.models import (
    TestConfiguration,
    TestExecution,
    PerformanceResult,
    PerformanceAnalysis,
    OptimizationRecommendation,
)

class Phase1ModelDatabaseTests(TestCase):
    def setUp(self):
        # Create standard test user
        self.user = User.objects.create_user(
            username='tester@internal.dev',
            email='tester@internal.dev',
            password='Password123!'
        )

        # 1. Create Application
        self.app = Application.objects.create(
            user=self.user,
            name='Payment Gateway API',
            target_url='http://backend:8000/api/sample-target/',
            description='Core payment microservice for performance load tests.'
        )

        # 2. Create TestConfiguration
        self.config = TestConfiguration.objects.create(
            application=self.app,
            name='High Concurrency Load Test',
            target_endpoint='/api/sample-target/',
            test_type='Load',
            virtual_users=50,
            duration=60,
            ramp_up=5,
            threshold_avg_latency=400.0,
            threshold_p95_latency=750.0,
            threshold_error_rate=1.5,
            threshold_min_throughput=25.0
        )

    def test_01_application_model_creation_and_properties(self):
        """Verify Application fields, timestamps, and base_url alias."""
        self.assertEqual(self.app.name, 'Payment Gateway API')
        self.assertEqual(self.app.target_url, 'http://backend:8000/api/sample-target/')
        self.assertEqual(self.app.base_url, 'http://backend:8000/api/sample-target/')
        self.assertEqual(self.app.status, 'Active')
        self.assertIsNotNone(self.app.created_at)
        self.assertIsNotNone(self.app.updated_at)
        self.assertIn('Payment Gateway API', str(self.app))

    def test_02_test_configuration_sla_thresholds(self):
        """Verify TestConfiguration fields, SLA values, and legacy synchronization."""
        self.assertEqual(self.config.virtual_users, 50)
        self.assertEqual(self.config.duration, 60)
        self.assertEqual(self.config.ramp_up, 5)
        self.assertEqual(self.config.threshold_avg_latency, 400.0)
        self.assertEqual(self.config.threshold_p95_latency, 750.0)
        self.assertEqual(self.config.threshold_error_rate, 1.5)
        self.assertEqual(self.config.threshold_min_throughput, 25.0)
        # Check backward compatibility legacy threshold_max_latency
        self.assertEqual(self.config.threshold_max_latency, 400)
        self.assertEqual(self.config.target_endpoint, '/api/sample-target/')

    def test_03_test_execution_sources_and_states(self):
        """Verify TestExecution can be created for both MANUAL_UI and JENKINS_CI."""
        manual_exec = TestExecution.objects.create(
            test_configuration=self.config,
            status='RUNNING',
            execution_source='MANUAL_UI',
            logs='Initiated from React web dashboard.'
        )
        self.assertEqual(manual_exec.status, 'RUNNING')
        self.assertEqual(manual_exec.execution_source, 'MANUAL_UI')
        self.assertEqual(manual_exec.run_id, f"exec-{manual_exec.id}")

        ci_exec = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED',
            execution_source='JENKINS_CI',
            logs='Pipeline Build #12 automated benchmark.'
        )
        self.assertEqual(ci_exec.status, 'COMPLETED')
        self.assertEqual(ci_exec.execution_source, 'JENKINS_CI')

    def test_04_failed_execution_without_performance_results(self):
        """Ensure failed or aborted executions can exist cleanly without results or analysis."""
        failed_exec = TestExecution.objects.create(
            test_configuration=self.config,
            status='FAILED',
            execution_source='JENKINS_CI',
            failure_reason='Connection refused on target port 8000.'
        )
        self.assertEqual(failed_exec.status, 'FAILED')
        self.assertEqual(failed_exec.failure_reason, 'Connection refused on target port 8000.')
        # Confirm no associated PerformanceResult or PerformanceAnalysis exists
        self.assertFalse(hasattr(failed_exec, 'result'))

    def test_05_performance_result_creation_and_p99(self):
        """Verify PerformanceResult fields, p99 percentile, and 1-to-1 link."""
        exec_run = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED',
            execution_source='MANUAL_UI'
        )
        result = PerformanceResult.objects.create(
            execution=exec_run,
            total_requests=2500,
            successful_requests=2490,
            failed_requests=10,
            avg_response_time=45.2,
            min_response_time=12.0,
            max_response_time=320.0,
            p50=38.0,
            p90=62.0,
            p95=85.0,
            p99=145.0,
            throughput=208.5,
            error_rate=0.4,
            is_passed=True
        )
        self.assertEqual(result.p99, 145.0)
        self.assertEqual(result.execution, exec_run)
        self.assertEqual(exec_run.result, result)

    def test_06_one_to_one_constraint_on_performance_result(self):
        """Enforce strict 1-to-1 constraint preventing duplicate PerformanceResults for one execution."""
        exec_run = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED'
        )
        PerformanceResult.objects.create(
            execution=exec_run,
            total_requests=100,
            avg_response_time=50.0
        )
        # Attempting to attach a second result to the same execution must raise IntegrityError
        with self.assertRaises(IntegrityError):
            PerformanceResult.objects.create(
                execution=exec_run,
                total_requests=200,
                avg_response_time=60.0
            )

    def test_07_performance_analysis_and_one_to_one_constraint(self):
        """Verify PerformanceAnalysis creation, overall status, and 1-to-1 constraint."""
        exec_run = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED'
        )
        result = PerformanceResult.objects.create(
            execution=exec_run,
            total_requests=5000,
            avg_response_time=120.0,
            p95=450.0,
            error_rate=0.2,
            throughput=150.0
        )
        analysis = PerformanceAnalysis.objects.create(
            performance_result=result,
            overall_status='WARNING',
            total_issues_detected=1,
            warning_issues_count=1,
            critical_issues_count=0,
            detected_issues_summary=[{
                'rule_id': 'R-LAT-02',
                'severity': 'WARNING',
                'metric': 'avg_response_time',
                'actual': 120.0,
                'threshold': 100.0,
                'message': 'Average latency exceeded threshold.'
            }]
        )
        self.assertEqual(analysis.overall_status, 'WARNING')
        self.assertEqual(analysis.total_issues_detected, 1)
        self.assertEqual(result.analysis, analysis)

        # Attempting to attach a second analysis to the same result must raise IntegrityError
        with self.assertRaises(IntegrityError):
            PerformanceAnalysis.objects.create(
                performance_result=result,
                overall_status='CRITICAL',
                total_issues_detected=2
            )

    def test_08_multiple_optimization_recommendations_per_analysis(self):
        """Verify multiple recommendations can be linked to a single PerformanceAnalysis (1-to-Many)."""
        exec_run = TestExecution.objects.create(
            test_configuration=self.config,
            status='COMPLETED'
        )
        result = PerformanceResult.objects.create(
            execution=exec_run,
            total_requests=1000,
            avg_response_time=350.0,
            p95=950.0,
            error_rate=2.5
        )
        analysis = PerformanceAnalysis.objects.create(
            performance_result=result,
            overall_status='CRITICAL',
            total_issues_detected=2,
            critical_issues_count=2
        )

        rec1 = OptimizationRecommendation.objects.create(
            performance_analysis=analysis,
            category='DATABASE',
            severity='HIGH',
            title='Investigate Slow Query Latency & Missing Indexes',
            rationale='P95 response time of 950.0ms exceeded critical threshold of 800.0ms.',
            suggested_action='1. Check database slow query log. 2. Verify indexes on foreign keys.',
            expected_impact='Alleviates query-level I/O contention under concurrent load.'
        )

        rec2 = OptimizationRecommendation.objects.create(
            performance_analysis=analysis,
            category='SERVER_CONFIG',
            severity='HIGH',
            title='Tune WSGI Worker Concurrency & Database Connection Pool',
            rationale='Error rate of 2.50% exceeded maximum allowable threshold of 1.00%.',
            suggested_action='1. Review Gunicorn worker counts. 2. Increase MySQL max_connections.',
            expected_impact='Prevents worker exhaustion and stabilizes transaction error rates.'
        )

        # Verify 1-to-Many relationship
        recommendations = analysis.recommendations.all()
        self.assertEqual(recommendations.count(), 2)
        self.assertIn(rec1, recommendations)
        self.assertIn(rec2, recommendations)
        self.assertEqual(rec1.performance_analysis, analysis)
        self.assertEqual(rec2.performance_analysis, analysis)

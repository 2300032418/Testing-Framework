"""
Unified Execution Processing Service
Automated Performance Testing Framework

Provides a single canonical pipeline for processing test execution results.
Reused identically by:
1. Jenkins CI management command (evaluate_ci_performance)
2. Manual UI test execution (StartExecutionView)
3. API test suite and background workers
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from django.db import transaction
from django.utils import timezone

from apps.core.metrics import record_execution_metric
from apps.performance.models import (
    TestExecution,
    PerformanceResult,
    PerformanceAnalysis,
    OptimizationRecommendation,
    Report,
)
from apps.performance.services.metrics_parser import MetricsParser
from apps.performance.services.analysis_engine import AnalysisEngine
from apps.performance.services.recommendation_engine import RecommendationEngine

logger = logging.getLogger(__name__)

class UnifiedExecutionService:
    """
    Central service that transforms raw JMeter telemetry into persisted
    statistical results, rule-based diagnostic analysis, and optimization recommendations.
    """

    @classmethod
    def process_jtl_results(
        cls,
        execution: TestExecution,
        jtl_path: str,
        threshold_overrides: Optional[Dict[str, Any]] = None,
        fallback_duration: float = 10.0
    ) -> Dict[str, Any]:
        """
        Parses JTL, evaluates SLA thresholds via AnalysisEngine, generates recommendations,
        and atomically persists all records in MySQL.
        
        If JTL is missing or invalid, execution is marked FAILED and no result/analysis records are created.
        """
        config = execution.test_configuration

        # 1. Validate JTL file existence and content
        if not jtl_path or not os.path.exists(jtl_path):
            failure_reason = f"JTL results file not found at: {jtl_path}"
            cls.mark_execution_failed(execution, failure_reason)
            return {'status': 'FAILED', 'error': failure_reason}

        if os.path.getsize(jtl_path) == 0:
            failure_reason = f"JTL results file is empty (0 bytes): {jtl_path}"
            cls.mark_execution_failed(execution, failure_reason)
            return {'status': 'FAILED', 'error': failure_reason}

        # 2. Parse JTL metrics using NIST Type-7 parser
        try:
            metrics = MetricsParser.parse_jtl(jtl_path, fallback_duration=fallback_duration)
        except Exception as e:
            failure_reason = f"Failed to parse JTL file: {str(e)}"
            cls.mark_execution_failed(execution, failure_reason)
            return {'status': 'FAILED', 'error': failure_reason}

        # 3. Assemble configured SLA thresholds
        thresholds = {
            'threshold_avg_latency': float(config.threshold_avg_latency),
            'threshold_p95_latency': float(config.threshold_p95_latency),
            'threshold_error_rate': float(config.threshold_error_rate),
            'threshold_min_throughput': float(config.threshold_min_throughput),
        }
        if threshold_overrides:
            for k, v in threshold_overrides.items():
                if v is not None:
                    thresholds[k] = float(v)
        thresholds['threshold_p95_critical'] = round(thresholds['threshold_p95_latency'] * 1.5, 2)

        # 4. Canonical Analysis Engine Evaluation
        analysis_data = AnalysisEngine.evaluate(metrics, thresholds)

        # 5. Canonical Recommendation Engine Generation
        recommendations_data = RecommendationEngine.generate_recommendations(analysis_data)

        # 6. Atomic Database Persistence
        with transaction.atomic():
            prev_status = (
                TestExecution.objects.filter(pk=execution.pk)
                .values_list('status', flat=True)
                .first()
            )
            # Create or update PerformanceResult
            perf_result, _ = PerformanceResult.objects.update_or_create(
                execution=execution,
                defaults={
                    'total_requests': metrics['total_requests'],
                    'successful_requests': metrics['successful_requests'],
                    'failed_requests': metrics['failed_requests'],
                    'avg_response_time': metrics['avg_response_time'],
                    'min_response_time': metrics['min_response_time'],
                    'max_response_time': metrics['max_response_time'],
                    'p50': metrics['p50'],
                    'p90': metrics['p90'],
                    'p95': metrics['p95'],
                    'p99': metrics['p99'],
                    'throughput': metrics['throughput'],
                    'error_rate': metrics['error_rate'],
                    'is_passed': analysis_data['is_passed'],
                }
            )

            # Create or update PerformanceAnalysis
            perf_analysis, _ = PerformanceAnalysis.objects.update_or_create(
                performance_result=perf_result,
                defaults={
                    'overall_status': analysis_data['overall_status'],
                    'total_issues_detected': analysis_data['total_issues_detected'],
                    'critical_issues_count': analysis_data['critical_issues_count'],
                    'warning_issues_count': analysis_data['warning_issues_count'],
                    'detected_issues_summary': analysis_data['detected_issues_summary'],
                }
            )

            # Refresh recommendations
            perf_analysis.recommendations.all().delete()
            recom_objects = [
                OptimizationRecommendation(
                    performance_analysis=perf_analysis,
                    category=r['category'],
                    severity=r['severity'],
                    title=r['title'],
                    rationale=r['rationale'],
                    suggested_action=r['suggested_action'],
                    expected_impact=r['expected_impact']
                )
                for r in recommendations_data
            ]
            OptimizationRecommendation.objects.bulk_create(recom_objects)

            # Create or update Report record
            report_summary = {
                'metrics': metrics,
                'thresholds': thresholds,
                'overall_status': analysis_data['overall_status'],
                'is_passed': analysis_data['is_passed'],
                'critical_count': analysis_data['critical_issues_count'],
                'warning_count': analysis_data['warning_issues_count'],
            }
            analysis_summary = {
                'findings': analysis_data['detected_issues_summary'],
                'recommendations': recommendations_data,
            }
            Report.objects.update_or_create(
                execution=execution,
                defaults={
                    'metrics_summary': report_summary,
                    'analysis_summary': analysis_summary,
                    'status': 'COMPLETED' if analysis_data['is_passed'] else 'UNSTABLE' if analysis_data['overall_status'] == 'WARNING' else 'FAILED',
                }
            )

            # Finalize Execution
            execution.status = 'COMPLETED'
            execution.ended_at = timezone.now()
            execution.failure_reason = ''
            execution.save()

        if prev_status not in ('COMPLETED', 'FAILED', 'CANCELLED'):
            test_type = config.test_type if config else 'Unknown'
            record_execution_metric('COMPLETED', test_type)

        logger.info(
            f"Execution {execution.run_id} processed successfully. "
            f"Status: {analysis_data['overall_status']} | Recommendations: {len(recommendations_data)}"
        )

        return {
            'status': 'SUCCESS',
            'execution': execution,
            'result': perf_result,
            'analysis': perf_analysis,
            'recommendations': recommendations_data,
            'metrics': metrics,
            'analysis_data': analysis_data,
        }

    @classmethod
    def process_in_memory_metrics(
        cls,
        execution: TestExecution,
        metrics_data: Dict[str, Any],
        threshold_overrides: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Processes pre-calculated or synthetic in-memory metrics (used by API test suites).
        Missing metric keys are stored as None rather than coerced to zero.
        """
        config = execution.test_configuration
        thresholds = {
            'threshold_avg_latency': float(config.threshold_avg_latency),
            'threshold_p95_latency': float(config.threshold_p95_latency),
            'threshold_error_rate': float(config.threshold_error_rate),
            'threshold_min_throughput': float(config.threshold_min_throughput),
        }
        if threshold_overrides:
            for k, v in threshold_overrides.items():
                if v is not None:
                    thresholds[k] = float(v)
        thresholds['threshold_p95_critical'] = round(thresholds['threshold_p95_latency'] * 1.5, 2)

        def _opt_int(key: str):
            val = metrics_data.get(key)
            return int(val) if val is not None and val != '' else None

        def _opt_float(key: str):
            val = metrics_data.get(key)
            return round(float(val), 2) if val is not None and val != '' else None

        normalized_metrics = {
            'total_requests': _opt_int('total_requests'),
            'successful_requests': _opt_int('successful_requests'),
            'failed_requests': _opt_int('failed_requests'),
            'avg_response_time': _opt_float('avg_response_time'),
            'min_response_time': _opt_float('min_response_time'),
            'max_response_time': _opt_float('max_response_time'),
            'p50': _opt_float('p50'),
            'p90': _opt_float('p90'),
            'p95': _opt_float('p95'),
            'p99': _opt_float('p99'),
            'throughput': _opt_float('throughput'),
            'error_rate': _opt_float('error_rate'),
        }

        analysis_data = AnalysisEngine.evaluate(normalized_metrics, thresholds)
        recommendations_data = RecommendationEngine.generate_recommendations(analysis_data)

        with transaction.atomic():
            prev_status = (
                TestExecution.objects.filter(pk=execution.pk)
                .values_list('status', flat=True)
                .first()
            )
            perf_result, _ = PerformanceResult.objects.update_or_create(
                execution=execution,
                defaults={
                    'total_requests': normalized_metrics['total_requests'],
                    'successful_requests': normalized_metrics['successful_requests'],
                    'failed_requests': normalized_metrics['failed_requests'],
                    'avg_response_time': normalized_metrics['avg_response_time'],
                    'min_response_time': normalized_metrics['min_response_time'],
                    'max_response_time': normalized_metrics['max_response_time'],
                    'p50': normalized_metrics['p50'],
                    'p90': normalized_metrics['p90'],
                    'p95': normalized_metrics['p95'],
                    'p99': normalized_metrics['p99'],
                    'throughput': normalized_metrics['throughput'],
                    'error_rate': normalized_metrics['error_rate'],
                    'is_passed': analysis_data['is_passed'],
                }
            )

            perf_analysis, _ = PerformanceAnalysis.objects.update_or_create(
                performance_result=perf_result,
                defaults={
                    'overall_status': analysis_data['overall_status'],
                    'total_issues_detected': analysis_data['total_issues_detected'],
                    'critical_issues_count': analysis_data['critical_issues_count'],
                    'warning_issues_count': analysis_data['warning_issues_count'],
                    'detected_issues_summary': analysis_data['detected_issues_summary'],
                }
            )

            perf_analysis.recommendations.all().delete()
            recom_objects = [
                OptimizationRecommendation(
                    performance_analysis=perf_analysis,
                    category=r['category'],
                    severity=r['severity'],
                    title=r['title'],
                    rationale=r['rationale'],
                    suggested_action=r['suggested_action'],
                    expected_impact=r['expected_impact']
                )
                for r in recommendations_data
            ]
            OptimizationRecommendation.objects.bulk_create(recom_objects)

            # Create or update Report record
            report_summary = {
                'metrics': normalized_metrics,
                'thresholds': thresholds,
                'overall_status': analysis_data['overall_status'],
                'is_passed': analysis_data['is_passed'],
                'critical_count': analysis_data['critical_issues_count'],
                'warning_count': analysis_data['warning_issues_count'],
            }
            analysis_summary = {
                'findings': analysis_data['detected_issues_summary'],
                'recommendations': recommendations_data,
            }
            Report.objects.update_or_create(
                execution=execution,
                defaults={
                    'metrics_summary': report_summary,
                    'analysis_summary': analysis_summary,
                    'status': 'COMPLETED' if analysis_data['is_passed'] else 'UNSTABLE' if analysis_data['overall_status'] == 'WARNING' else 'FAILED',
                }
            )

            execution.status = 'COMPLETED'
            execution.ended_at = timezone.now()
            execution.save()

        if prev_status not in ('COMPLETED', 'FAILED', 'CANCELLED'):
            test_type = config.test_type if config else 'Unknown'
            record_execution_metric('COMPLETED', test_type)

        return {
            'status': 'SUCCESS',
            'execution': execution,
            'result': perf_result,
            'analysis': perf_analysis,
            'recommendations': recommendations_data,
        }

    @classmethod
    def mark_execution_failed(cls, execution: TestExecution, reason: str):
        """
        Transitions execution to FAILED and records the explicit failure reason.
        Strictly guarantees NO PerformanceResult or PerformanceAnalysis records are created.
        """
        with transaction.atomic():
            prev_status = (
                TestExecution.objects.filter(pk=execution.pk)
                .values_list('status', flat=True)
                .first()
            )
            if prev_status == 'COMPLETED':
                logger.warning(
                    f"Ignoring mark_execution_failed for already COMPLETED execution {execution.run_id}."
                )
                return

            PerformanceResult.objects.filter(execution=execution).delete()
            execution.status = 'FAILED'
            execution.ended_at = timezone.now()
            execution.failure_reason = reason
            execution.save()

        if prev_status not in ('COMPLETED', 'FAILED', 'CANCELLED'):
            test_type = (
                execution.test_configuration.test_type
                if execution.test_configuration_id
                else 'Unknown'
            )
            record_execution_metric('FAILED', test_type)
        logger.warning(f"Execution {execution.run_id} marked FAILED: {reason}")

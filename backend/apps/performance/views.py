import logging
import threading
from pathlib import Path
from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound
from django.conf import settings
from django.db import connections
from django.db.models import Avg
from django.http import HttpResponse, FileResponse

from apps.applications.models import Application
from .models import (
    TestConfiguration,
    TestExecution,
    PerformanceResult,
    PerformanceAnalysis,
    OptimizationRecommendation,
    Report,
)
from .serializers import (
    TestConfigurationSerializer,
    TestExecutionSerializer,
    PerformanceResultSerializer,
    PerformanceAnalysisSerializer,
    OptimizationRecommendationSerializer,
    ReportSerializer,
)
from .services.unified_execution_service import UnifiedExecutionService
from .services.jmeter_runner import JMeterExecutionEngine

logger = logging.getLogger(__name__)

class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class TestConfigurationListCreateView(generics.ListCreateAPIView):
    """
    List test configurations for user's applications or create a new test configuration.
    Supports filtering by ?application=<id>.
    """
    serializer_class = TestConfigurationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = TestConfiguration.objects.filter(
            application__user=self.request.user
        ).select_related('application')

        app_id = self.request.query_params.get('application')
        if app_id:
            qs = qs.filter(application_id=app_id)
        return qs

    def perform_create(self, serializer):
        app = serializer.validated_data['application']
        if app.user != self.request.user:
            raise PermissionDenied("You do not have permission to attach test configurations to this application.")
        serializer.save()


class TestConfigurationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a specific test configuration.
    Safe deletion: prevents deletion if an execution is currently RUNNING.
    """
    serializer_class = TestConfigurationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TestConfiguration.objects.filter(application__user=self.request.user)

    def perform_destroy(self, instance):
        if instance.executions.filter(status='RUNNING').exists():
            raise PermissionDenied("Cannot delete test configuration while active executions are RUNNING.")
        instance.delete()


class TestExecutionListView(generics.ListAPIView):
    """
    List test executions initiated across the user's applications.
    Supports filtering:
      - ?application=<id>
      - ?status=<PENDING|RUNNING|COMPLETED|FAILED>
      - ?source=<MANUAL_UI|JENKINS_CI>
    Ordered newest-first with pagination.
    """
    serializer_class = TestExecutionSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardPagination

    def get_queryset(self):
        qs = TestExecution.objects.filter(
            test_configuration__application__user=self.request.user
        ).select_related(
            'test_configuration',
            'test_configuration__application',
            'report',
            'result',
            'result__analysis'
        ).prefetch_related('result__analysis__recommendations')

        app_id = self.request.query_params.get('application')
        if app_id:
            qs = qs.filter(test_configuration__application_id=app_id)

        status_param = self.request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        source_param = self.request.query_params.get('source')
        if source_param:
            qs = qs.filter(execution_source=source_param.upper())

        return qs.order_by('-created_at', '-id')


class TestExecutionDetailView(generics.RetrieveAPIView):
    """
    Retrieve execution state, telemetry logs, and metrics for a specific test run.
    """
    serializer_class = TestExecutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TestExecution.objects.filter(
            test_configuration__application__user=self.request.user
        ).select_related(
            'test_configuration',
            'test_configuration__application',
            'report',
            'result',
            'result__analysis'
        ).prefetch_related('result__analysis__recommendations')


class ExecutionResultsDetailView(APIView):
    """
    Retrieve performance metrics (P50, P90, P95, P99, error rate, throughput)
    for a specific execution.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        try:
            execution = TestExecution.objects.get(
                id=pk,
                test_configuration__application__user=request.user
            )
        except TestExecution.DoesNotExist:
            raise NotFound("Execution not found or access denied.")

        if not hasattr(execution, 'result') or execution.result is None:
            return Response(
                {'error': 'No performance metrics available for this execution.'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PerformanceResultSerializer(execution.result)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ExecutionAnalysisDetailView(APIView):
    """
    Retrieve intelligent analysis findings and nested recommendations for an execution.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        try:
            execution = TestExecution.objects.get(
                id=pk,
                test_configuration__application__user=request.user
            )
        except TestExecution.DoesNotExist:
            raise NotFound("Execution not found or access denied.")

        if not hasattr(execution, 'result') or not hasattr(execution.result, 'analysis'):
            return Response(
                {'error': 'No performance analysis available for this execution.'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PerformanceAnalysisSerializer(execution.result.analysis)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ExecutionRecommendationsListView(APIView):
    """
    List optimization recommendations generated for a specific execution.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        try:
            execution = TestExecution.objects.get(
                id=pk,
                test_configuration__application__user=request.user
            )
        except TestExecution.DoesNotExist:
            raise NotFound("Execution not found or access denied.")

        if not hasattr(execution, 'result') or not hasattr(execution.result, 'analysis'):
            return Response([], status=status.HTTP_200_OK)

        recommendations = execution.result.analysis.recommendations.all()
        serializer = OptimizationRecommendationSerializer(recommendations, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StartExecutionView(APIView):
    """
    Initiates a performance test execution (source='MANUAL_UI').
    Uses the unified processing pipeline (UnifiedExecutionService).
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        test_id = request.data.get('testId') or request.data.get('testConfigId')
        if not test_id:
            return Response(
                {'error': 'testId or testConfigId is required to start test execution.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            test_config = TestConfiguration.objects.get(
                id=test_id,
                application__user=request.user
            )
        except TestConfiguration.DoesNotExist:
            return Response(
                {'error': 'Test configuration not found or access denied.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check for concurrent running executions for this user
        max_concurrent = getattr(settings, 'JMETER_MAX_CONCURRENT_RUNS', 1)
        active_runs = TestExecution.objects.filter(
            test_configuration__application__user=request.user,
            status='RUNNING'
        ).count()
        if active_runs >= max_concurrent:
            return Response(
                {'error': 'A performance test is already running. Please wait for it to complete.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        # Create execution record with source='MANUAL_UI'
        execution = TestExecution.objects.create(
            test_configuration=test_config,
            status='PENDING',
            execution_source='MANUAL_UI'
        )

        run_async = bool(request.data.get('asyncExecution')) and 'metrics' not in request.data

        if run_async:
            def _execute_in_background(exec_id: int):
                try:
                    exec_obj = TestExecution.objects.select_related(
                        'test_configuration', 'test_configuration__application'
                    ).get(id=exec_id)
                    run_data = JMeterExecutionEngine.execute_test(exec_obj)
                    jtl_path = run_data.get('jtl_path')
                    if jtl_path and exec_obj.status != 'FAILED':
                        UnifiedExecutionService.process_jtl_results(exec_obj, jtl_path)
                except ValidationError as ve:
                    try:
                        exec_obj = TestExecution.objects.get(id=exec_id)
                        UnifiedExecutionService.mark_execution_failed(exec_obj, str(ve.detail))
                    except Exception:
                        logger.exception("Failed marking execution %s as failed after ValidationError", exec_id)
                except Exception as e:
                    logger.exception("Background JMeter execution failed for %s", exec_id)
                    try:
                        exec_obj = TestExecution.objects.get(id=exec_id)
                        UnifiedExecutionService.mark_execution_failed(exec_obj, f"Execution Engine Error: {str(e)}")
                    except Exception:
                        pass
                finally:
                    connections.close_all()

            worker = threading.Thread(target=_execute_in_background, args=(execution.id,), daemon=True)
            worker.start()
            serializer = TestExecutionSerializer(execution)
            return Response(serializer.data, status=status.HTTP_202_ACCEPTED)

        try:
            # Deterministic test metrics supplied (e.g. unit tests or mock runs)
            if 'metrics' in request.data:
                UnifiedExecutionService.process_in_memory_metrics(execution, request.data['metrics'])
            else:
                # Trigger headless Apache JMeter execution engine
                run_data = JMeterExecutionEngine.execute_test(execution)
                jtl_path = run_data.get('jtl_path')
                if jtl_path and execution.status != 'FAILED':
                    UnifiedExecutionService.process_jtl_results(execution, jtl_path)
        except ValidationError as ve:
            UnifiedExecutionService.mark_execution_failed(execution, str(ve.detail))
            return Response({'error': str(ve.detail)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            UnifiedExecutionService.mark_execution_failed(execution, f"Execution Engine Error: {str(e)}")
            return Response({'error': execution.failure_reason}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        serializer = TestExecutionSerializer(execution)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PerformanceResultListView(generics.ListAPIView):
    """
    Retrieve all performance benchmark results for the authenticated user.
    """
    serializer_class = PerformanceResultSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PerformanceResult.objects.filter(
            execution__test_configuration__application__user=self.request.user
        ).select_related('execution', 'execution__test_configuration', 'analysis').order_by('-created_at')


class ReportListView(generics.ListAPIView):
    """
    List all generated performance reports for the authenticated user.
    """
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Report.objects.filter(
            execution__test_configuration__application__user=self.request.user
        ).select_related(
            'execution',
            'execution__test_configuration',
            'execution__test_configuration__application',
            'execution__result',
            'execution__result__analysis',
        )
        source_param = self.request.query_params.get('source')
        if source_param:
            qs = qs.filter(execution__execution_source=source_param.upper())
        status_param = self.request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())
        return qs.order_by('-generated_at')


class ReportDetailView(generics.RetrieveAPIView):
    """
    Retrieve specific JSON report summary and telemetry payload.
    """
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Report.objects.filter(
            execution__test_configuration__application__user=self.request.user
        )


class ReportHtmlView(APIView):
    """
    Retrieve a rendered HTML report for an execution.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        try:
            report = Report.objects.get(
                id=pk,
                execution__test_configuration__application__user=request.user
            )
        except Report.DoesNotExist:
            raise NotFound("Report not found or access denied.")

        execution = report.execution
        metrics = report.metrics_summary.get('metrics', {})
        analysis_summary = report.analysis_summary or {}
        findings = analysis_summary.get('findings', [])
        recommendations = analysis_summary.get('recommendations', [])
        overall_status = report.metrics_summary.get('overall_status', 'UNKNOWN')

        def _fmt_val(val, suffix=''):
            return f"{val}{suffix}" if val is not None else "N/A"

        status_color = "#10b981" if overall_status == 'HEALTHY' else "#f59e0b" if overall_status == 'WARNING' else "#ef4444"

        html_body = f"""<!DOCTYPE html>
<html>
<head>
    <title>Report - {execution.run_id}</title>
    <style>
        body {{ font-family: sans-serif; background: #f8fafc; margin: 0; padding: 20px; color: #1e293b; }}
        .card {{ background: #fff; padding: 24px; border-radius: 8px; max-width: 900px; margin: 0 auto; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .badge {{ background: {status_color}; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="card">
        <h1>Performance Diagnostic Report</h1>
        <p>Execution: <strong>{execution.run_id}</strong> | Status: <span class="badge">{overall_status}</span></p>
        <p>Application: <strong>{execution.test_configuration.application.name}</strong></p>
        <hr>
        <h2>Metrics Summary</h2>
        <p>Avg Latency: <strong>{_fmt_val(metrics.get('avg_response_time'), ' ms')}</strong> | P95: <strong>{_fmt_val(metrics.get('p95'), ' ms')}</strong> | Throughput: <strong>{_fmt_val(metrics.get('throughput'), ' req/s')}</strong> | Error Rate: <strong>{_fmt_val(metrics.get('error_rate'), '%')}</strong></p>
        <h2>Optimization Recommendations ({len(recommendations)})</h2>
        <ul>
            {"".join(f"<li><strong>[{r['severity']}] {r['title']}</strong> ({r['category']})<br>{r['suggested_action']}</li>" for r in recommendations)}
        </ul>
    </div>
</body>
</html>
"""
        return HttpResponse(html_body, content_type='text/html')


class ReportJtlView(APIView):
    """
    Safely stream the raw Apache JMeter JTL file for an authorized report/execution
    without exposing server filesystem paths.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        try:
            report = Report.objects.select_related('execution').get(
                id=pk,
                execution__test_configuration__application__user=request.user
            )
        except Report.DoesNotExist:
            raise NotFound("Report not found or access denied.")

        run_id = str(report.execution.run_id)
        candidate = Path(settings.BASE_DIR) / 'storage' / 'executions' / run_id / 'results.jtl'
        if not candidate.exists() or candidate.stat().st_size == 0:
            if report.execution.execution_source == 'JENKINS_CI':
                ci_candidate = Path(settings.BASE_DIR).parent / 'devops' / 'jenkins' / 'reports' / 'ci_test_result.jtl'
                if ci_candidate.exists() and ci_candidate.stat().st_size > 0:
                    candidate = ci_candidate

        if not candidate.exists() or candidate.stat().st_size == 0:
            return Response(
                {'error': 'Raw JMeter JTL artifact is not available for this execution.'},
                status=status.HTTP_404_NOT_FOUND
            )

        with open(candidate, 'rb') as f:
            jtl_bytes = f.read()
        response = HttpResponse(jtl_bytes, content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{run_id}-results.jtl"'
        return response


class DashboardSummaryView(APIView):
    """
    Returns aggregated KPIs, health distribution, and chronological trend telemetry
    for the authenticated user's dashboard.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user = request.user
        total_apps = Application.objects.filter(user=user).count()
        total_configs = TestConfiguration.objects.filter(application__user=user).count()
        executions = TestExecution.objects.filter(test_configuration__application__user=user)
        total_execs = executions.count()
        completed_execs = executions.filter(status='COMPLETED').count()
        failed_execs = executions.filter(status='FAILED').count()

        results = PerformanceResult.objects.filter(execution__in=executions)
        results_count = results.count()
        passed_results = results.filter(is_passed=True).count()
        pass_rate = round((passed_results / results_count * 100.0), 1) if results_count > 0 else 0.0

        agg = results.aggregate(
            avg_lat=Avg('avg_response_time'),
            avg_p95=Avg('p95'),
            avg_tp=Avg('throughput'),
        )
        avg_response_time = round(float(agg['avg_lat'] or 0.0), 2)
        avg_p95_latency = round(float(agg['avg_p95'] or 0.0), 2)
        avg_throughput = round(float(agg['avg_tp'] or 0.0), 2)

        analyses = PerformanceAnalysis.objects.filter(performance_result__execution__in=executions)
        healthy_count = analyses.filter(overall_status='HEALTHY').count()
        warning_count = analyses.filter(overall_status='WARNING').count()
        critical_count = analyses.filter(overall_status='CRITICAL').count()

        # Backend precedence across recorded state: CRITICAL > WARNING > HEALTHY
        latest_analysis = analyses.order_by('-analyzed_at', '-id').first()
        if latest_analysis:
            overall_status = latest_analysis.overall_status
        elif failed_execs > 0 and completed_execs == 0:
            overall_status = 'CRITICAL'
        else:
            overall_status = 'HEALTHY' if total_execs > 0 else 'NO_DATA'

        recommendations_count = OptimizationRecommendation.objects.filter(
            performance_analysis__performance_result__execution__in=executions
        ).count()

        trend_qs = (
            executions.filter(status='COMPLETED', result__isnull=False)
            .select_related('test_configuration', 'test_configuration__application', 'result', 'result__analysis')
            .order_by('-created_at', '-id')[:15]
        )
        trends = []
        for ex in reversed(list(trend_qs)):
            res = ex.result
            analysis = getattr(res, 'analysis', None)
            trends.append({
                'id': ex.id,
                'runId': ex.run_id,
                'timestamp': (ex.started_at or ex.created_at).isoformat(),
                'executionSource': ex.execution_source,
                'appName': ex.test_configuration.application.name,
                'testName': ex.test_configuration.name,
                'avgResponseTime': res.avg_response_time,
                'p95': res.p95,
                'throughput': res.throughput,
                'errorRate': res.error_rate,
                'overallStatus': analysis.overall_status if analysis else ('HEALTHY' if res.is_passed else 'CRITICAL'),
            })

        return Response({
            'totalApplications': total_apps,
            'totalConfigurations': total_configs,
            'totalExecutions': total_execs,
            'completedExecutions': completed_execs,
            'failedExecutions': failed_execs,
            'passRate': pass_rate,
            'avgResponseTime': avg_response_time,
            'avgP95Latency': avg_p95_latency,
            'avgThroughput': avg_throughput,
            'overallStatus': overall_status,
            'totalRecommendations': recommendations_count,
            'healthDistribution': {
                'HEALTHY': healthy_count,
                'WARNING': warning_count,
                'CRITICAL': critical_count,
            },
            'trends': trends,
        }, status=status.HTTP_200_OK)

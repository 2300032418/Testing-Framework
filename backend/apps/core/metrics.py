"""
Prometheus Metrics Registry and Exporter for Performance Testing Framework
Collects real process, system, HTTP, and performance test telemetry.
"""
import time
import os
import logging
from django.http import HttpResponse
from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST,
    REGISTRY
)

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

logger = logging.getLogger(__name__)

# ==============================================================================
# 1. System & Host Hardware Telemetry (Real System Metrics)
# ==============================================================================
SYSTEM_CPU_USAGE = Gauge(
    'system_cpu_usage_percent',
    'Current host CPU utilization percentage across all cores'
)

SYSTEM_MEMORY_PERCENT = Gauge(
    'system_memory_usage_percent',
    'Current host RAM utilization percentage'
)

SYSTEM_MEMORY_USED_BYTES = Gauge(
    'system_memory_used_bytes',
    'Current host RAM used in bytes'
)

SYSTEM_MEMORY_TOTAL_BYTES = Gauge(
    'system_memory_total_bytes',
    'Total host physical RAM in bytes'
)

PROCESS_CPU_USAGE = Gauge(
    'process_cpu_usage_percent',
    'CPU utilization percentage of the Django backend process'
)

PROCESS_MEMORY_RSS_BYTES = Gauge(
    'process_memory_rss_bytes',
    'Resident set size (physical RAM) consumed by Django backend process in bytes'
)

# ==============================================================================
# 2. Application HTTP Traffic Telemetry (Request Rate & Latency)
# ==============================================================================
HTTP_REQUESTS_TOTAL = Counter(
    'django_http_requests_total',
    'Total count of HTTP requests processed by Django backend',
    ['method', 'handler', 'status']
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    'django_http_request_duration_seconds',
    'HTTP request duration histogram in seconds',
    ['method', 'handler'],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
)

HTTP_ACTIVE_REQUESTS = Gauge(
    'django_http_active_requests',
    'Number of HTTP requests currently being handled by Django backend'
)

# ==============================================================================
# 3. Performance Testing Engine Telemetry (Execution Status & Metrics)
# ==============================================================================
PERF_EXECUTIONS_TOTAL = Counter(
    'perf_test_executions_total',
    'Total performance test executions initiated',
    ['status', 'test_type']
)

PERF_ACTIVE_VIRTUAL_USERS = Gauge(
    'perf_test_active_virtual_users',
    'Current count of active JMeter virtual users generating load'
)

PERF_LAST_DURATION_SECONDS = Gauge(
    'perf_test_last_execution_duration_seconds',
    'Execution duration of the most recent performance test'
)

PERF_LAST_THROUGHPUT_RPS = Gauge(
    'perf_test_last_execution_throughput_rps',
    'Measured throughput in requests per second of the most recent performance test'
)

PERF_LAST_ERROR_RATE_PERCENT = Gauge(
    'perf_test_last_execution_error_rate_percent',
    'Error rate percentage of the most recent performance test'
)

PERF_LAST_AVG_LATENCY_MS = Gauge(
    'perf_test_last_execution_avg_response_time_ms',
    'Average response time in milliseconds of the most recent performance test'
)

# ==============================================================================
# Telemetry Refresh & Exporter View
# ==============================================================================
def update_system_metrics():
    """Polls real OS and process metrics using psutil."""
    if not PSUTIL_AVAILABLE:
        return

    try:
        # System CPU & RAM
        SYSTEM_CPU_USAGE.set(psutil.cpu_percent(interval=None))
        vmem = psutil.virtual_memory()
        SYSTEM_MEMORY_PERCENT.set(vmem.percent)
        SYSTEM_MEMORY_USED_BYTES.set(vmem.used)
        SYSTEM_MEMORY_TOTAL_BYTES.set(vmem.total)

        # Process CPU & RAM
        process = psutil.Process(os.getpid())
        PROCESS_CPU_USAGE.set(process.cpu_percent(interval=None))
        PROCESS_MEMORY_RSS_BYTES.set(process.memory_info().rss)
    except Exception:
        logger.exception("Failed to collect host/process system metrics for Prometheus.")


def record_execution_metric(status: str, test_type: str = 'Unknown'):
    """Increments PERF_EXECUTIONS_TOTAL counter for a completed or failed execution."""
    try:
        PERF_EXECUTIONS_TOTAL.labels(
            status=str(status or 'UNKNOWN'),
            test_type=str(test_type or 'Unknown')
        ).inc()
    except Exception:
        logger.exception("Failed to increment perf_test_executions_total counter.")


def update_database_execution_stats():
    """Syncs active virtual users and latest completed execution metrics from database."""
    try:
        from apps.performance.models import TestExecution

        active_tests = TestExecution.objects.filter(status='RUNNING').select_related('test_configuration')
        total_vusers = sum(
            test.test_configuration.virtual_users
            for test in active_tests
            if test.test_configuration_id and test.test_configuration
        )
        PERF_ACTIVE_VIRTUAL_USERS.set(total_vusers)

        # Update last completed execution metrics if present
        last_exec = (
            TestExecution.objects.filter(status='COMPLETED')
            .select_related('result')
            .order_by('-ended_at', '-id')
            .first()
        )
        if last_exec:
            if last_exec.started_at and last_exec.ended_at:
                duration_sec = max((last_exec.ended_at - last_exec.started_at).total_seconds(), 0.0)
            else:
                duration_sec = 0.0
            PERF_LAST_DURATION_SECONDS.set(round(duration_sec, 3))

            res = getattr(last_exec, 'result', None)
            if res:
                PERF_LAST_THROUGHPUT_RPS.set(float(res.throughput or 0.0))
                PERF_LAST_ERROR_RATE_PERCENT.set(float(res.error_rate or 0.0))
                PERF_LAST_AVG_LATENCY_MS.set(float(res.avg_response_time or 0.0))
            else:
                PERF_LAST_THROUGHPUT_RPS.set(0.0)
                PERF_LAST_ERROR_RATE_PERCENT.set(0.0)
                PERF_LAST_AVG_LATENCY_MS.set(0.0)
        else:
            PERF_LAST_DURATION_SECONDS.set(0.0)
            PERF_LAST_THROUGHPUT_RPS.set(0.0)
            PERF_LAST_ERROR_RATE_PERCENT.set(0.0)
            PERF_LAST_AVG_LATENCY_MS.set(0.0)
    except Exception:
        logger.exception("Failed to update database execution stats for Prometheus metrics.")


def metrics_view(request):
    """
    Exposes Prometheus text-formatted metrics at /metrics and /api/metrics/
    """
    update_system_metrics()
    update_database_execution_stats()
    return HttpResponse(generate_latest(REGISTRY), content_type=CONTENT_TYPE_LATEST)

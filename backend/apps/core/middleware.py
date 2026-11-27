"""
Prometheus Monitoring Middleware for Django REST Framework
Tracks real request rates, response times, HTTP statuses, and active requests.
"""
import time
from .metrics import (
    HTTP_REQUESTS_TOTAL,
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_ACTIVE_REQUESTS
)

class PrometheusMonitoringMiddleware:
    """
    Intercepts all incoming HTTP requests to record latency, traffic rate,
    status codes, and active concurrent requests.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Ignore prometheus scrape requests from inflating latency histograms
        if request.path.startswith('/metrics') or request.path.startswith('/api/metrics'):
            return self.get_response(request)

        HTTP_ACTIVE_REQUESTS.inc()
        start_time = time.perf_counter()

        try:
            response = self.get_response(request)
            status_code = str(response.status_code)
        except Exception:
            status_code = '500'
            raise
        finally:
            elapsed_seconds = time.perf_counter() - start_time
            HTTP_ACTIVE_REQUESTS.dec()

            # Normalize handler path to avoid label cardinality explosion
            handler = self._normalize_path(request.path)
            method = request.method

            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                handler=handler,
                status=status_code
            ).inc()

            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                handler=handler
            ).observe(elapsed_seconds)

        return response

    @staticmethod
    def _normalize_path(path: str) -> str:
        """Simplifies REST endpoint URLs to clean grouping labels."""
        if path.startswith('/api/sample-target'):
            return '/api/sample-target/'
        elif path.startswith('/api/health'):
            return '/api/health/'
        elif path.startswith('/api/executions'):
            return '/api/executions/'
        elif path.startswith('/api/tests'):
            return '/api/tests/'
        elif path.startswith('/api/applications'):
            return '/api/applications/'
        elif path.startswith('/api/results'):
            return '/api/results/'
        elif path.startswith('/api/reports'):
            return '/api/reports/'
        elif path.startswith('/api/auth'):
            return '/api/auth/'
        elif path.startswith('/admin'):
            return '/admin/'
        return path[:40]

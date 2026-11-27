from django.db import models
from django.utils import timezone
from apps.applications.models import Application

class TestConfiguration(models.Model):
    """
    Test scenario configuration specifying JMeter workload profiles
    and SLA performance thresholds.
    """
    TEST_TYPE_CHOICES = [
        ('Load', 'Load Test (Standard Concurrency)'),
        ('Stress', 'Stress Test (Saturation Benchmark)'),
        ('Spike', 'Spike Test (Sudden Surge)'),
    ]

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='test_configurations',
        help_text='Target application for this test configuration.'
    )
    name = models.CharField(
        max_length=255,
        help_text='Identifier name for the test scenario.'
    )
    test_type = models.CharField(
        max_length=20,
        choices=TEST_TYPE_CHOICES,
        default='Load'
    )
    virtual_users = models.PositiveIntegerField(
        default=100,
        help_text='Number of concurrent virtual users (threads).'
    )
    duration = models.PositiveIntegerField(
        default=180,
        help_text='Total test duration in seconds.'
    )
    ramp_up = models.PositiveIntegerField(
        default=30,
        help_text='Ramp-up period in seconds to reach max virtual users.'
    )
    threshold_max_latency = models.PositiveIntegerField(
        default=300,
        help_text='Maximum acceptable average response time in ms.'
    )
    threshold_error_rate = models.FloatField(
        default=1.0,
        help_text='Maximum acceptable failure/error rate percentage.'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} [{self.test_type}] ({self.application.name})"


class TestExecution(models.Model):
    """
    Instance of a performance test scenario executed by the testing engine.
    Maintains status lifecycle, audit timestamps, and execution logs.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('RUNNING', 'Running'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    test_configuration = models.ForeignKey(
        TestConfiguration,
        on_delete=models.CASCADE,
        related_name='executions',
        help_text='The test configuration executed in this run.'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    logs = models.TextField(blank=True, default='')
    failure_reason = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def run_id(self):
        return f"exec-{self.id}"

    def __str__(self):
        return f"{self.run_id} - {self.test_configuration.name} [{self.status}]"


class PerformanceResult(models.Model):
    """
    Statistical performance telemetry and percentile metrics generated
    from a completed test execution run.
    """
    execution = models.OneToOneField(
        TestExecution,
        on_delete=models.CASCADE,
        related_name='result',
        help_text='The test execution run corresponding to these metrics.'
    )
    total_requests = models.PositiveIntegerField(
        default=0,
        help_text='Total count of requests processed during the test run.'
    )
    avg_response_time = models.FloatField(
        default=0.0,
        help_text='Mean response latency in milliseconds.'
    )
    min_response_time = models.FloatField(
        default=0.0,
        help_text='Minimum response latency in milliseconds.'
    )
    max_response_time = models.FloatField(
        default=0.0,
        help_text='Maximum response latency in milliseconds.'
    )
    p50 = models.FloatField(
        default=0.0,
        help_text='50th percentile (median) response latency in ms.'
    )
    p90 = models.FloatField(
        default=0.0,
        help_text='90th percentile response latency in ms.'
    )
    p95 = models.FloatField(
        default=0.0,
        help_text='95th percentile response latency in ms.'
    )
    throughput = models.FloatField(
        default=0.0,
        help_text='Completed transactions per second (req/s).'
    )
    error_rate = models.FloatField(
        default=0.0,
        help_text='Percentage of total requests resulting in errors.'
    )
    successful_requests = models.PositiveIntegerField(
        default=0,
        help_text='Total count of successful (HTTP 2xx/3xx) transactions.'
    )
    failed_requests = models.PositiveIntegerField(
        default=0,
        help_text='Total count of failed (HTTP 4xx/5xx/timeout) requests.'
    )
    is_passed = models.BooleanField(
        default=True,
        help_text='True if metrics met configured SLA thresholds.'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Results for {self.execution.run_id}: {self.avg_response_time}ms avg, {self.throughput} req/s"


class Report(models.Model):
    """
    Formal performance diagnostic report archive containing aggregated
    execution summaries and export payloads.
    """
    execution = models.OneToOneField(
        TestExecution,
        on_delete=models.CASCADE,
        related_name='report',
        help_text='Associated test execution run.'
    )
    metrics_summary = models.JSONField(
        default=dict,
        help_text='Structured JSON summary of performance telemetry.'
    )
    status = models.CharField(
        max_length=50,
        default='GENERATED'
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-generated_at']

    def __str__(self):
        return f"Report for {self.execution.run_id} ({self.status})"

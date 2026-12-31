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
    target_endpoint = models.CharField(
        max_length=255,
        default='/',
        help_text='Target API endpoint path (e.g. /api/sample-target/).'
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
    # Configurable SLA Performance Thresholds
    threshold_avg_latency = models.FloatField(
        default=500.0,
        help_text='Maximum acceptable average response time in milliseconds.'
    )
    threshold_max_latency = models.PositiveIntegerField(
        default=500,
        help_text='Legacy alias for threshold_avg_latency in milliseconds.'
    )
    threshold_p95_latency = models.FloatField(
        default=800.0,
        help_text='Maximum acceptable 95th percentile (P95) response time in milliseconds.'
    )
    threshold_error_rate = models.FloatField(
        default=1.0,
        help_text='Maximum acceptable failure/error rate percentage (e.g., 1.0 = 1.0%).'
    )
    threshold_min_throughput = models.FloatField(
        default=1.0,
        help_text='Minimum acceptable throughput in requests per second (req/s).'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['application', '-created_at']),
        ]

    def save(self, *args, **kwargs):
        # Sync legacy threshold_max_latency with threshold_avg_latency
        if self.threshold_avg_latency:
            self.threshold_max_latency = int(self.threshold_avg_latency)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} [{self.test_type}] ({self.application.name})"


class TestExecution(models.Model):
    """
    Instance of a performance test scenario executed by the testing engine.
    Maintains status lifecycle, execution source, audit timestamps, and logs.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('RUNNING', 'Running'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    EXECUTION_SOURCE_CHOICES = [
        ('MANUAL_UI', 'Manual Dashboard Execution'),
        ('JENKINS_CI', 'Jenkins CI Pipeline Execution'),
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
    execution_source = models.CharField(
        max_length=20,
        choices=EXECUTION_SOURCE_CHOICES,
        default='MANUAL_UI',
        help_text='Source that initiated this test execution run.'
    )
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    logs = models.TextField(blank=True, default='')
    failure_reason = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['execution_source', '-created_at']),
        ]

    @property
    def run_id(self):
        return f"exec-{self.id}"

    def __str__(self):
        return f"{self.run_id} - {self.test_configuration.name} [{self.status}] ({self.execution_source})"


class PerformanceResult(models.Model):
    """
    Statistical performance telemetry and percentile metrics generated
    from a completed test execution run.
    Maintains a strict 1-to-1 relationship with TestExecution.
    """
    execution = models.OneToOneField(
        TestExecution,
        on_delete=models.CASCADE,
        related_name='result',
        help_text='The test execution run corresponding to these metrics.'
    )
    total_requests = models.PositiveIntegerField(
        default=0,
        null=True,
        blank=True,
        help_text='Total count of requests processed during the test run.'
    )
    successful_requests = models.PositiveIntegerField(
        default=0,
        null=True,
        blank=True,
        help_text='Total count of successful (HTTP 2xx/3xx) transactions.'
    )
    failed_requests = models.PositiveIntegerField(
        default=0,
        null=True,
        blank=True,
        help_text='Total count of failed (HTTP 4xx/5xx/timeout) requests.'
    )
    avg_response_time = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='Mean response latency in milliseconds.'
    )
    min_response_time = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='Minimum response latency in milliseconds.'
    )
    max_response_time = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='Maximum response latency in milliseconds.'
    )
    p50 = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='50th percentile (median) response latency in ms.'
    )
    p90 = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='90th percentile response latency in ms.'
    )
    p95 = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='95th percentile response latency in ms.'
    )
    p99 = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='99th percentile response latency in ms.'
    )
    throughput = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='Completed transactions per second (req/s).'
    )
    error_rate = models.FloatField(
        default=0.0,
        null=True,
        blank=True,
        help_text='Percentage of total requests resulting in errors.'
    )
    is_passed = models.BooleanField(
        default=True,
        help_text='True if metrics met configured SLA thresholds.'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_passed', '-created_at']),
        ]

    def __str__(self):
        return f"Results for {self.execution.run_id}: {self.avg_response_time:.1f}ms avg, {self.throughput:.1f} req/s"


class PerformanceAnalysis(models.Model):
    """
    Intelligent performance analysis evaluating actual metrics against configurable
    SLA thresholds using an explainable, rule-based diagnostic engine.
    Has a strict 1-to-1 relationship with PerformanceResult.
    """
    STATUS_CHOICES = [
        ('HEALTHY', 'Healthy (Meets All SLAs)'),
        ('WARNING', 'Warning (Moderate Latency or Throughput Issues)'),
        ('CRITICAL', 'Critical (Severe Latency Spike or Excessive Errors)'),
    ]

    performance_result = models.OneToOneField(
        PerformanceResult,
        on_delete=models.CASCADE,
        related_name='analysis',
        help_text='The performance result dataset evaluated in this analysis.'
    )
    overall_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='HEALTHY',
        help_text='Overall calculated health verdict based on rule precedence (CRITICAL > WARNING > HEALTHY).'
    )
    total_issues_detected = models.PositiveIntegerField(
        default=0,
        help_text='Total count of triggered warning and critical rules.'
    )
    critical_issues_count = models.PositiveIntegerField(
        default=0,
        help_text='Count of critical rule violations detected.'
    )
    warning_issues_count = models.PositiveIntegerField(
        default=0,
        help_text='Count of warning rule violations detected.'
    )
    detected_issues_summary = models.JSONField(
        default=list,
        blank=True,
        help_text='Structured JSON list of rule violations and mathematical triggers.'
    )
    analyzed_at = models.DateTimeField(
        auto_now_add=True,
        help_text='Timestamp when the analysis engine evaluated this result.'
    )

    class Meta:
        ordering = ['-analyzed_at']
        indexes = [
            models.Index(fields=['overall_status', '-analyzed_at']),
        ]

    def __str__(self):
        return f"Analysis for {self.performance_result.execution.run_id} [{self.overall_status}]"


class OptimizationRecommendation(models.Model):
    """
    Actionable engineering optimization recommendation generated from detected issues.
    Maintains a foreign key relationship with PerformanceAnalysis (1-to-Many).
    """
    CATEGORY_CHOICES = [
        ('DATABASE', 'Database Indexing & Query Optimization'),
        ('CACHING', 'Application & In-Memory Caching (Redis)'),
        ('SERVER_CONFIG', 'Server Concurrency & Connection Pooling'),
        ('NETWORK', 'Network, Keep-Alive & Payload Compression'),
        ('CODE_LOGIC', 'Application Code & Compute Optimization'),
        ('BASELINE', 'Benchmark Baseline Management'),
    ]

    SEVERITY_CHOICES = [
        ('HIGH', 'High Severity'),
        ('MEDIUM', 'Medium Severity'),
        ('LOW', 'Low Severity (Informational)'),
    ]

    performance_analysis = models.ForeignKey(
        PerformanceAnalysis,
        on_delete=models.CASCADE,
        related_name='recommendations',
        help_text='Parent analysis that triggered this recommendation.'
    )
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default='DATABASE',
        help_text='Domain category of the proposed engineering remediation.'
    )
    severity = models.CharField(
        max_length=20,
        choices=SEVERITY_CHOICES,
        default='MEDIUM',
        help_text='Priority level for implementing this recommendation.'
    )
    title = models.CharField(
        max_length=255,
        help_text='Concise summary of the optimization advice.'
    )
    rationale = models.TextField(
        help_text='Explainability narrative: why this recommendation was triggered.'
    )
    suggested_action = models.TextField(
        help_text='Practical, concrete step-by-step engineering instructions.'
    )
    expected_impact = models.TextField(
        help_text='Qualitative expected benefit based on performance patterns.'
    )
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['performance_analysis', 'severity']),
            models.Index(fields=['category']),
        ]

    def __str__(self):
        return f"[{self.severity}] {self.title} ({self.category})"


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
    analysis_summary = models.JSONField(
        default=dict,
        blank=True,
        help_text='Structured JSON summary of diagnostic findings and recommendations.'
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

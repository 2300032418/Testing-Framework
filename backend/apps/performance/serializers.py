from rest_framework import serializers
from apps.applications.models import Application
from .models import (
    TestConfiguration,
    TestExecution,
    PerformanceResult,
    PerformanceAnalysis,
    OptimizationRecommendation,
    Report,
)

class OptimizationRecommendationSerializer(serializers.ModelSerializer):
    suggestedAction = serializers.CharField(source='suggested_action', read_only=True)
    expectedImpact = serializers.CharField(source='expected_impact', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = OptimizationRecommendation
        fields = (
            'id', 'category', 'severity', 'title', 'rationale',
            'suggestedAction', 'expectedImpact', 'createdAt'
        )


class PerformanceAnalysisSerializer(serializers.ModelSerializer):
    overallStatus = serializers.CharField(source='overall_status', read_only=True)
    totalIssuesDetected = serializers.IntegerField(source='total_issues_detected', read_only=True)
    criticalIssuesCount = serializers.IntegerField(source='critical_issues_count', read_only=True)
    warningIssuesCount = serializers.IntegerField(source='warning_issues_count', read_only=True)
    detectedIssuesSummary = serializers.JSONField(source='detected_issues_summary', read_only=True)
    analyzedAt = serializers.DateTimeField(source='analyzed_at', read_only=True)
    recommendations = OptimizationRecommendationSerializer(many=True, read_only=True)

    class Meta:
        model = PerformanceAnalysis
        fields = (
            'id', 'overallStatus', 'totalIssuesDetected', 'criticalIssuesCount',
            'warningIssuesCount', 'detectedIssuesSummary', 'analyzedAt', 'recommendations'
        )


class PerformanceResultSerializer(serializers.ModelSerializer):
    executionId = serializers.CharField(source='execution.run_id', read_only=True)
    testName = serializers.CharField(source='execution.test_configuration.name', read_only=True)
    appName = serializers.CharField(source='execution.test_configuration.application.name', read_only=True)
    totalRequests = serializers.IntegerField(source='total_requests', allow_null=True, required=False)
    avgResponseTime = serializers.FloatField(source='avg_response_time', allow_null=True, required=False)
    minResponseTime = serializers.FloatField(source='min_response_time', allow_null=True, required=False)
    maxResponseTime = serializers.FloatField(source='max_response_time', allow_null=True, required=False)
    p50 = serializers.FloatField(allow_null=True, required=False)
    p90 = serializers.FloatField(allow_null=True, required=False)
    p95 = serializers.FloatField(allow_null=True, required=False)
    p99 = serializers.FloatField(allow_null=True, required=False)
    throughput = serializers.FloatField(allow_null=True, required=False)
    successfulRequests = serializers.IntegerField(source='successful_requests', allow_null=True, required=False)
    failedRequests = serializers.IntegerField(source='failed_requests', allow_null=True, required=False)
    errorRate = serializers.FloatField(source='error_rate', allow_null=True, required=False)
    isPassed = serializers.BooleanField(source='is_passed')
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    analysis = PerformanceAnalysisSerializer(read_only=True)

    class Meta:
        model = PerformanceResult
        fields = (
            'id', 'executionId', 'testName', 'appName',
            'totalRequests', 'avgResponseTime', 'minResponseTime', 'maxResponseTime',
            'p50', 'p90', 'p95', 'p99',
            'throughput', 'errorRate', 'successfulRequests', 'failedRequests',
            'isPassed', 'analysis', 'createdAt'
        )


class TestConfigurationSerializer(serializers.ModelSerializer):
    appId = serializers.PrimaryKeyRelatedField(
        source='application',
        queryset=Application.objects.all(),
        write_only=True
    )
    applicationId = serializers.IntegerField(source='application.id', read_only=True)
    applicationName = serializers.CharField(source='application.name', read_only=True)
    appName = serializers.CharField(source='application.name', read_only=True)
    targetUrl = serializers.CharField(source='application.target_url', read_only=True)
    targetEndpoint = serializers.CharField(source='target_endpoint', required=False, default='/')
    virtualUsers = serializers.IntegerField(source='virtual_users')
    testType = serializers.CharField(source='test_type')
    rampUp = serializers.IntegerField(source='ramp_up')
    # Configurable SLA Thresholds
    thresholdAvgLatency = serializers.FloatField(source='threshold_avg_latency', required=False, default=500.0)
    thresholdMaxLatency = serializers.IntegerField(source='threshold_max_latency', required=False, default=500)
    thresholdP95Latency = serializers.FloatField(source='threshold_p95_latency', required=False, default=800.0)
    thresholdErrorRate = serializers.FloatField(source='threshold_error_rate', required=False, default=1.0)
    thresholdMinThroughput = serializers.FloatField(source='threshold_min_throughput', required=False, default=1.0)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = TestConfiguration
        fields = (
            'id', 'appId', 'applicationId', 'name', 'testType', 'applicationName', 'appName', 'targetUrl',
            'targetEndpoint', 'virtualUsers', 'duration', 'rampUp',
            'thresholdAvgLatency', 'thresholdMaxLatency', 'thresholdP95Latency',
            'thresholdErrorRate', 'thresholdMinThroughput', 'createdAt'
        )
        read_only_fields = ('id', 'applicationId', 'createdAt')

    def validate_testType(self, value):
        mapping = {'load': 'Load', 'stress': 'Stress', 'spike': 'Spike'}
        normalized = mapping.get(str(value).strip().lower())
        if not normalized:
            raise serializers.ValidationError("Test scenario must be LOAD, STRESS, or SPIKE.")
        return normalized

    def validate_targetEndpoint(self, value):
        val = (value or '/').strip()
        if not val.startswith('/'):
            val = f"/{val}"
        return val

    def validate_virtualUsers(self, value):
        if value < 1 or value > 50000:
            raise serializers.ValidationError("Virtual users must be between 1 and 50,000.")
        return value

    def validate_duration(self, value):
        if value < 10:
            raise serializers.ValidationError("Test duration must be at least 10 seconds.")
        return value

    def validate_thresholdAvgLatency(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("Average latency threshold must be greater than 0 ms.")
        return value

    def validate_thresholdMaxLatency(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("Maximum latency threshold must be greater than 0 ms.")
        return value

    def validate_thresholdP95Latency(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("P95 latency threshold must be greater than 0 ms.")
        return value

    def validate_thresholdErrorRate(self, value):
        if value is None or value < 0 or value > 100:
            raise serializers.ValidationError("Error rate threshold must be between 0% and 100%.")
        return value

    def validate_thresholdMinThroughput(self, value):
        if value is None or value < 0:
            raise serializers.ValidationError("Minimum throughput threshold must be 0 or greater.")
        return value

    def validate(self, attrs):
        duration = attrs.get('duration', self.instance.duration if self.instance else 180)
        ramp_up = attrs.get('ramp_up', self.instance.ramp_up if self.instance else 30)

        if ramp_up < 0:
            raise serializers.ValidationError({
                "rampUp": "Ramp-up period cannot be negative."
            })
        if ramp_up >= duration:
            raise serializers.ValidationError({
                "rampUp": "Ramp-up period must be strictly less than the total test duration."
            })

        # Keep threshold_avg_latency and legacy threshold_max_latency synchronized
        if 'threshold_avg_latency' in attrs and 'threshold_max_latency' not in attrs:
            attrs['threshold_max_latency'] = int(attrs['threshold_avg_latency'])
        elif 'threshold_max_latency' in attrs and 'threshold_avg_latency' not in attrs:
            attrs['threshold_avg_latency'] = float(attrs['threshold_max_latency'])

        return attrs


class TestExecutionSerializer(serializers.ModelSerializer):
    runId = serializers.CharField(source='run_id', read_only=True)
    testConfigId = serializers.IntegerField(source='test_configuration.id', read_only=True)
    applicationId = serializers.IntegerField(source='test_configuration.application.id', read_only=True)
    testName = serializers.CharField(source='test_configuration.name', read_only=True)
    appName = serializers.CharField(source='test_configuration.application.name', read_only=True)
    targetUrl = serializers.CharField(source='test_configuration.application.target_url', read_only=True)
    targetEndpoint = serializers.CharField(source='test_configuration.target_endpoint', read_only=True)
    testType = serializers.CharField(source='test_configuration.test_type', read_only=True)
    virtualUsers = serializers.IntegerField(source='test_configuration.virtual_users', read_only=True)
    duration = serializers.IntegerField(source='test_configuration.duration', read_only=True)
    rampUp = serializers.IntegerField(source='test_configuration.ramp_up', read_only=True)
    thresholds = serializers.SerializerMethodField()
    executionSource = serializers.CharField(source='execution_source', read_only=True)
    startedAt = serializers.DateTimeField(source='started_at', read_only=True)
    endedAt = serializers.DateTimeField(source='ended_at', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    failureReason = serializers.CharField(source='failure_reason', read_only=True)
    result = PerformanceResultSerializer(read_only=True)

    class Meta:
        model = TestExecution
        fields = (
            'id', 'runId', 'testConfigId', 'applicationId', 'testName', 'appName',
            'targetUrl', 'targetEndpoint', 'testType', 'virtualUsers', 'duration', 'rampUp',
            'thresholds', 'status', 'executionSource', 'startedAt', 'endedAt',
            'logs', 'failureReason', 'result', 'created_at', 'createdAt'
        )
        read_only_fields = ('id', 'runId', 'created_at', 'createdAt')

    def get_thresholds(self, obj):
        report_thresholds = None
        try:
            report = getattr(obj, 'report', None)
            if report and isinstance(report.metrics_summary, dict):
                report_thresholds = report.metrics_summary.get('thresholds')
        except Exception:
            report_thresholds = None

        cfg = obj.test_configuration
        avg_lat = (
            float(report_thresholds['threshold_avg_latency'])
            if report_thresholds and report_thresholds.get('threshold_avg_latency') is not None
            else float(cfg.threshold_avg_latency)
        )
        p95_lat = (
            float(report_thresholds['threshold_p95_latency'])
            if report_thresholds and report_thresholds.get('threshold_p95_latency') is not None
            else float(cfg.threshold_p95_latency)
        )
        err_rate = (
            float(report_thresholds['threshold_error_rate'])
            if report_thresholds and report_thresholds.get('threshold_error_rate') is not None
            else float(cfg.threshold_error_rate)
        )
        min_tp = (
            float(report_thresholds['threshold_min_throughput'])
            if report_thresholds and report_thresholds.get('threshold_min_throughput') is not None
            else float(cfg.threshold_min_throughput)
        )
        p95_crit = (
            float(report_thresholds['threshold_p95_critical'])
            if report_thresholds and report_thresholds.get('threshold_p95_critical') is not None
            else round(p95_lat * 1.5, 2)
        )
        return {
            'thresholdAvgLatency': avg_lat,
            'thresholdP95Latency': p95_lat,
            'thresholdP95Critical': p95_crit,
            'thresholdErrorRate': err_rate,
            'thresholdMinThroughput': min_tp,
        }


class ReportSerializer(serializers.ModelSerializer):
    executionPk = serializers.IntegerField(source='execution.id', read_only=True)
    executionId = serializers.CharField(source='execution.run_id', read_only=True)
    executionSource = serializers.CharField(source='execution.execution_source', read_only=True)
    testName = serializers.CharField(source='execution.test_configuration.name', read_only=True)
    appName = serializers.CharField(source='execution.test_configuration.application.name', read_only=True)
    overallStatus = serializers.SerializerMethodField()
    metrics = serializers.SerializerMethodField()
    analysis = serializers.JSONField(source='analysis_summary', read_only=True)
    hasJson = serializers.SerializerMethodField()
    hasHtml = serializers.SerializerMethodField()
    hasJtl = serializers.SerializerMethodField()
    generatedAt = serializers.DateTimeField(source='generated_at', read_only=True)

    class Meta:
        model = Report
        fields = (
            'id', 'executionPk', 'executionId', 'executionSource', 'testName', 'appName',
            'status', 'overallStatus', 'metrics', 'analysis',
            'hasJson', 'hasHtml', 'hasJtl', 'generatedAt'
        )

    def get_overallStatus(self, obj):
        if isinstance(obj.metrics_summary, dict) and obj.metrics_summary.get('overall_status'):
            return obj.metrics_summary['overall_status']
        try:
            return obj.execution.result.analysis.overall_status
        except Exception:
            return obj.status

    def get_metrics(self, obj):
        if isinstance(obj.metrics_summary, dict) and 'metrics' in obj.metrics_summary and isinstance(obj.metrics_summary['metrics'], dict):
            return obj.metrics_summary['metrics']
        return obj.metrics_summary

    def get_hasJson(self, obj):
        return bool(obj.metrics_summary or obj.analysis_summary)

    def get_hasHtml(self, obj):
        return True

    def get_hasJtl(self, obj):
        from pathlib import Path
        from django.conf import settings
        run_jtl = Path(settings.BASE_DIR) / 'storage' / 'executions' / str(obj.execution.run_id) / 'results.jtl'
        if run_jtl.exists() and run_jtl.stat().st_size > 0:
            return True
        if obj.execution.execution_source == 'JENKINS_CI':
            ci_jtl = Path(settings.BASE_DIR).parent / 'devops' / 'jenkins' / 'reports' / 'ci_test_result.jtl'
            if ci_jtl.exists() and ci_jtl.stat().st_size > 0:
                return True
        return False

from rest_framework import serializers
from apps.applications.models import Application
from .models import TestConfiguration, TestExecution, PerformanceResult, Report

class TestConfigurationSerializer(serializers.ModelSerializer):
    appId = serializers.PrimaryKeyRelatedField(
        source='application',
        queryset=Application.objects.all(),
        write_only=True
    )
    applicationName = serializers.CharField(source='application.name', read_only=True)
    # appName is an alias to match the frontend's expected field name
    appName = serializers.CharField(source='application.name', read_only=True)
    targetUrl = serializers.CharField(source='application.target_url', read_only=True)
    virtualUsers = serializers.IntegerField(source='virtual_users')
    testType = serializers.CharField(source='test_type')
    rampUp = serializers.IntegerField(source='ramp_up')
    thresholdMaxLatency = serializers.IntegerField(source='threshold_max_latency')
    thresholdErrorRate = serializers.FloatField(source='threshold_error_rate')
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = TestConfiguration
        fields = (
            'id', 'appId', 'name', 'testType', 'applicationName', 'appName', 'targetUrl',
            'virtualUsers', 'duration', 'rampUp',
            'thresholdMaxLatency', 'thresholdErrorRate', 'createdAt'
        )
        read_only_fields = ('id', 'createdAt')

    def validate_virtualUsers(self, value):
        if value < 1 or value > 50000:
            raise serializers.ValidationError("Virtual users must be between 1 and 50,000.")
        return value

    def validate_duration(self, value):
        if value < 10:
            raise serializers.ValidationError("Test duration must be at least 10 seconds.")
        return value

    def validate(self, attrs):
        duration = attrs.get('duration', self.instance.duration if self.instance else 180)
        ramp_up = attrs.get('ramp_up', self.instance.ramp_up if self.instance else 30)

        if ramp_up >= duration:
            raise serializers.ValidationError({
                "rampUp": "Ramp-up period must be strictly less than the total test duration."
            })
        return attrs


class PerformanceResultSerializer(serializers.ModelSerializer):
    executionId = serializers.CharField(source='execution.run_id', read_only=True)
    testName = serializers.CharField(source='execution.test_configuration.name', read_only=True)
    appName = serializers.CharField(source='execution.test_configuration.application.name', read_only=True)
    totalRequests = serializers.IntegerField(source='total_requests')
    avgResponseTime = serializers.FloatField(source='avg_response_time')
    minResponseTime = serializers.FloatField(source='min_response_time')
    maxResponseTime = serializers.FloatField(source='max_response_time')
    successfulRequests = serializers.IntegerField(source='successful_requests')
    failedRequests = serializers.IntegerField(source='failed_requests')
    errorRate = serializers.FloatField(source='error_rate')
    isPassed = serializers.BooleanField(source='is_passed')
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = PerformanceResult
        fields = (
            'id', 'executionId', 'testName', 'appName',
            'totalRequests', 'avgResponseTime', 'minResponseTime', 'maxResponseTime',
            'p50', 'p90', 'p95',
            'throughput', 'errorRate', 'successfulRequests', 'failedRequests',
            'isPassed', 'createdAt'
        )


class TestExecutionSerializer(serializers.ModelSerializer):
    runId = serializers.CharField(source='run_id', read_only=True)
    testConfigId = serializers.IntegerField(source='test_configuration.id', read_only=True)
    testName = serializers.CharField(source='test_configuration.name', read_only=True)
    appName = serializers.CharField(source='test_configuration.application.name', read_only=True)
    virtualUsers = serializers.IntegerField(source='test_configuration.virtual_users', read_only=True)
    startedAt = serializers.DateTimeField(source='started_at', read_only=True)
    endedAt = serializers.DateTimeField(source='ended_at', read_only=True)
    failureReason = serializers.CharField(source='failure_reason', read_only=True)
    result = PerformanceResultSerializer(read_only=True)

    class Meta:
        model = TestExecution
        fields = (
            'id', 'runId', 'testConfigId', 'testName', 'appName',
            'virtualUsers', 'status', 'startedAt', 'endedAt',
            'logs', 'failureReason', 'result', 'created_at'
        )
        read_only_fields = ('id', 'runId', 'created_at')


class ReportSerializer(serializers.ModelSerializer):
    executionId = serializers.CharField(source='execution.run_id', read_only=True)
    testName = serializers.CharField(source='execution.test_configuration.name', read_only=True)
    appName = serializers.CharField(source='execution.test_configuration.application.name', read_only=True)
    metrics = serializers.JSONField(source='metrics_summary', read_only=True)
    generatedAt = serializers.DateTimeField(source='generated_at', read_only=True)

    class Meta:
        model = Report
        fields = ('id', 'executionId', 'testName', 'appName', 'status', 'metrics', 'generatedAt')

from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.applications.models import Application
from .models import TestConfiguration, TestExecution, PerformanceResult, Report
from .serializers import (
    TestConfigurationSerializer,
    TestExecutionSerializer,
    PerformanceResultSerializer,
    ReportSerializer,
)
from .services.execution_service import PerformanceExecutionService
from .services.jmeter_runner import JMeterExecutionEngine
from rest_framework.exceptions import ValidationError
from django.conf import settings

class TestConfigurationListCreateView(generics.ListCreateAPIView):
    """
    List test configurations for user's applications or create a new test configuration.
    """
    serializer_class = TestConfigurationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Only configurations for applications belonging to the user
        return TestConfiguration.objects.filter(application__user=self.request.user)

    def perform_create(self, serializer):
        # Validate that the selected application belongs to this user
        app = serializer.validated_data['application']
        if app.user != self.request.user:
            raise permissions.exceptions.PermissionDenied("You do not have access to this application.")
        serializer.save()


class TestConfigurationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a specific test configuration.
    """
    serializer_class = TestConfigurationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TestConfiguration.objects.filter(application__user=self.request.user)


class TestExecutionListView(generics.ListAPIView):
    """
    List all test executions initiated across the authenticated user's configurations.
    """
    serializer_class = TestExecutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TestExecution.objects.filter(
            test_configuration__application__user=self.request.user
        ).select_related('test_configuration', 'test_configuration__application', 'result')


class TestExecutionDetailView(generics.RetrieveAPIView):
    """
    Retrieve execution state, telemetry logs, and metrics for a specific test run.
    """
    serializer_class = TestExecutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TestExecution.objects.filter(
            test_configuration__application__user=self.request.user
        )


class StartExecutionView(APIView):
    """
    Creates an execution record for the selected test plan, initiates execution lifecycle,
    and returns initial execution telemetry.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        test_id = request.data.get('testId') or request.data.get('testConfigId')
        if not test_id:
            return Response(
                {'error': 'testId is required to start test execution.'},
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

        # Check for active running executions for this user to prevent concurrent overloading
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

        # Create execution record
        execution = TestExecution.objects.create(test_configuration=test_config)

        try:
            # If explicit test metrics were provided (e.g. deterministic testing / test suite)
            if 'metrics' in request.data:
                PerformanceExecutionService.start_execution(execution)
                PerformanceExecutionService.complete_execution_with_metrics(
                    execution, request.data['metrics']
                )
            else:
                # Trigger headless Apache JMeter execution engine
                JMeterExecutionEngine.execute_test(execution)
        except ValidationError as ve:
            execution.status = 'FAILED'
            err_msg = ve.detail if isinstance(ve.detail, str) else str(ve.detail)
            execution.failure_reason = err_msg
            execution.save()
            return Response({'error': err_msg}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            execution.status = 'FAILED'
            execution.failure_reason = f"JMeter Engine Error: {str(e)}"
            execution.save()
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
        ).select_related('execution', 'execution__test_configuration')


class ReportListView(generics.ListAPIView):
    """
    List all generated performance reports for the authenticated user.
    """
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Report.objects.filter(
            execution__test_configuration__application__user=self.request.user
        ).select_related('execution', 'execution__test_configuration')


class ReportDetailView(generics.RetrieveAPIView):
    """
    Retrieve specific report summary and telemetry payload.
    """
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Report.objects.filter(
            execution__test_configuration__application__user=self.request.user
        )

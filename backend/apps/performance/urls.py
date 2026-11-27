from django.urls import path
from .views import (
    TestConfigurationListCreateView,
    TestConfigurationDetailView,
    TestExecutionListView,
    TestExecutionDetailView,
    StartExecutionView,
    PerformanceResultListView,
    ReportListView,
    ReportDetailView,
)

urlpatterns = [
    # Test Configurations
    path('tests/', TestConfigurationListCreateView.as_view(), name='test-config-list-create'),
    path('tests/<int:pk>/', TestConfigurationDetailView.as_view(), name='test-config-detail'),

    # Executions
    path('executions/', TestExecutionListView.as_view(), name='execution-list'),
    path('executions/<int:pk>/', TestExecutionDetailView.as_view(), name='execution-detail'),
    path('executions/start/', StartExecutionView.as_view(), name='execution-start'),

    # Results & Reports
    path('results/', PerformanceResultListView.as_view(), name='result-list'),
    path('reports/', ReportListView.as_view(), name='report-list'),
    path('reports/<int:pk>/', ReportDetailView.as_view(), name='report-detail'),
]

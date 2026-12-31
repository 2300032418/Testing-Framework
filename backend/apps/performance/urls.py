from django.urls import path
from .views import (
    TestConfigurationListCreateView,
    TestConfigurationDetailView,
    TestExecutionListView,
    TestExecutionDetailView,
    ExecutionResultsDetailView,
    ExecutionAnalysisDetailView,
    ExecutionRecommendationsListView,
    StartExecutionView,
    PerformanceResultListView,
    ReportListView,
    ReportDetailView,
    ReportHtmlView,
    ReportJtlView,
    DashboardSummaryView,
)

urlpatterns = [
    # Dashboard Aggregates
    path('dashboard/summary/', DashboardSummaryView.as_view(), name='dashboard-summary'),

    # Test Configurations
    path('tests/', TestConfigurationListCreateView.as_view(), name='test-config-list-create'),
    path('tests/<int:pk>/', TestConfigurationDetailView.as_view(), name='test-config-detail'),

    # Executions
    path('executions/', TestExecutionListView.as_view(), name='execution-list'),
    path('executions/<int:pk>/', TestExecutionDetailView.as_view(), name='execution-detail'),
    path('executions/<int:pk>/results/', ExecutionResultsDetailView.as_view(), name='execution-results-detail'),
    path('executions/<int:pk>/analysis/', ExecutionAnalysisDetailView.as_view(), name='execution-analysis-detail'),
    path('executions/<int:pk>/recommendations/', ExecutionRecommendationsListView.as_view(), name='execution-recommendations-list'),
    path('executions/start/', StartExecutionView.as_view(), name='execution-start'),
    path('executions/manual-run/', StartExecutionView.as_view(), name='execution-manual-run'),

    # Results & Reports
    path('results/', PerformanceResultListView.as_view(), name='result-list'),
    path('reports/', ReportListView.as_view(), name='report-list'),
    path('reports/<int:pk>/', ReportDetailView.as_view(), name='report-detail'),
    path('reports/<int:pk>/html/', ReportHtmlView.as_view(), name='report-html'),
    path('reports/<int:pk>/jtl/', ReportJtlView.as_view(), name='report-jtl'),
]

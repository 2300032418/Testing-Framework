from django.contrib import admin
from django.urls import path, include
from apps.core.views import health_check, system_info, api_root, sample_target_app
from apps.core.metrics import metrics_view

urlpatterns = [
    path('', health_check, name='root-health'),
    path('admin/', admin.site.urls),

    # Prometheus Monitoring Metrics
    path('metrics', metrics_view, name='prometheus-metrics-root'),
    path('metrics/', metrics_view, name='prometheus-metrics'),
    path('api/metrics', metrics_view, name='prometheus-api-metrics-root'),
    path('api/metrics/', metrics_view, name='prometheus-api-metrics'),

    # Core System Endpoints & API Directory
    path('api/', api_root, name='api-root'),
    path('api/health/', health_check, name='api-health'),
    path('api/info/', system_info, name='api-info'),
    path('api/sample-target/', sample_target_app, name='sample-target-app'),

    # Authentication Module (JWT)
    path('api/auth/', include('apps.accounts.urls')),

    # Application Management Module
    path('api/applications/', include('apps.applications.urls')),

    # Performance Testing, Execution, Results & Reports Modules
    path('api/', include('apps.performance.urls')),
]

from django.contrib import admin
from django.urls import path, include
from apps.core.views import health_check, system_info, api_root, sample_target_app

urlpatterns = [
    path('', health_check, name='root-health'),
    path('admin/', admin.site.urls),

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

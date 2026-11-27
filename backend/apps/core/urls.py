from django.urls import path
from .views import health_check, system_info

urlpatterns = [
    path('health/', health_check, name='api-health'),
    path('info/', system_info, name='api-info'),
]

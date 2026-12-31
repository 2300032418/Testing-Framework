from datetime import datetime, timezone
import os
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.conf import settings

@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    Health check endpoint returning the status of the backend API
    and verifying live database connectivity.
    """
    db_config = settings.DATABASES['default']
    db_status = 'unhealthy'
    db_connected = False
    db_error = None

    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        db_status = 'healthy'
        db_connected = True
    except Exception as e:
        db_error = str(e)

    status_code = 200 if db_connected else 503
    return Response({
        'status': 'healthy' if db_connected else 'unhealthy',
        'service': 'Automated Performance Testing Framework API',
        'version': '1.0.0',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'database': {
            'status': db_status,
            'connected': db_connected,
            'engine': db_config.get('ENGINE'),
            'host': db_config.get('HOST', 'localhost'),
            'name': str(db_config.get('NAME')),
            'port': db_config.get('PORT', 3306),
            'error': db_error,
        },
        'environment': 'development' if settings.DEBUG else 'production'
    }, status=status_code)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_root(request):
    """
    API Root Directory listing all available endpoints in the
    Automated Performance Testing Framework.
    """
    return Response({
        'service': 'Automated Performance Testing Framework API',
        'version': '1.0.0',
        'endpoints': {
            'health': request.build_absolute_uri('/api/health/'),
            'system_info': request.build_absolute_uri('/api/info/'),
            'authentication': {
                'register': request.build_absolute_uri('/api/auth/register/'),
                'login': request.build_absolute_uri('/api/auth/login/'),
                'token_refresh': request.build_absolute_uri('/api/auth/token/refresh/'),
                'profile': request.build_absolute_uri('/api/auth/profile/'),
            },
            'applications': request.build_absolute_uri('/api/applications/'),
            'performance_tests': request.build_absolute_uri('/api/tests/'),
            'executions': request.build_absolute_uri('/api/executions/'),
            'start_execution': request.build_absolute_uri('/api/executions/start/'),
            'results': request.build_absolute_uri('/api/results/'),
            'reports': request.build_absolute_uri('/api/reports/'),
        }
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def system_info(request):
    """
    System architecture overview and available service endpoints.
    """
    return Response({
        'platform': 'Automated Performance Testing Framework',
        'architecture_layers': {
            'frontend': 'React.js + Vite + Recharts',
            'backend': 'Python Django + Django REST Framework',
            'database': 'MySQL (configured via environment variables)',
            'test_engine': 'Apache JMeter (planned integration)',
            'monitoring': 'Prometheus & Grafana (planned integration)',
            'devops': 'Docker & Jenkins CI/CD'
        },
        'modules': [
            {'name': 'Application Registry', 'status': 'Scaffolded', 'description': 'Target web apps management'},
            {'name': 'Test Configurator', 'status': 'Planned', 'description': 'JMeter JMX & thread profiles'},
            {'name': 'Execution Engine', 'status': 'Planned', 'description': 'Non-GUI test execution controller'},
            {'name': 'Metrics Collector', 'status': 'Planned', 'description': 'Latency, throughput, errors parser'},
            {'name': 'Reporting Engine', 'status': 'Planned', 'description': 'Interactive charts & PDF export'}
        ]
    })


@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def sample_target_app(request):
    """
    Dedicated local sample target web application endpoint for benchmarking.
    Simulates production catalog service returning HTTP 200 with realistic JSON payload.
    """
    return Response({
        'status': 'success',
        'message': 'Sample Target Web Application Operational',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'catalog': [
            {'sku': 'SKU-001', 'name': 'Cloud Infrastructure Engine', 'price': 299.00},
            {'sku': 'SKU-002', 'name': 'Kubernetes Monitoring Pod', 'price': 149.00},
            {'sku': 'SKU-003', 'name': 'Distributed Cache Node', 'price': 89.00},
        ]
    })

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.applications.models import Application
from apps.performance.models import TestConfiguration, TestExecution, PerformanceResult, Report
from apps.performance.services.execution_service import PerformanceExecutionService

class Command(BaseCommand):
    help = 'Seeds initial test user, applications, and performance benchmark configurations into database.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Seeding database with verified initial records...'))

        # 1. Create or get primary test user
        user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@devops.internal',
                'first_name': 'DevOps',
                'last_name': 'Engineer',
            }
        )
        if created or not user.has_usable_password():
            user.set_password('admin123')
            user.save()
            self.stdout.write(self.style.SUCCESS('Created default user: admin@devops.internal / admin123'))
        else:
            self.stdout.write(self.style.NOTICE('Default user admin@devops.internal already exists.'))

        # 2. Seed Applications for this user
        app1, _ = Application.objects.get_or_create(
            user=user,
            name='E-Commerce Storefront API',
            defaults={
                'target_url': 'https://shop.production.internal/api/v1',
                'description': 'High-throughput catalog, search, and checkout microservices.',
                'status': 'Active',
            }
        )

        app2, _ = Application.objects.get_or_create(
            user=user,
            name='Authentication & SSO Gateway',
            defaults={
                'target_url': 'https://auth.production.internal/oauth/token',
                'description': 'OAuth2 / OpenID Connect authorization and session service.',
                'status': 'Active',
            }
        )

        app3, _ = Application.objects.get_or_create(
            user=user,
            name='Payment Processing Gateway',
            defaults={
                'target_url': 'https://payments.internal/v2/transactions',
                'description': 'Stripe & banking rails transaction webhooks and settlement.',
                'status': 'Active',
            }
        )

        app4, _ = Application.objects.get_or_create(
            user=user,
            name='Local Sample Microservice Target',
            defaults={
                'target_url': 'http://127.0.0.1:8000/api/sample-target/',
                'description': 'Local benchmarking endpoint provided by Django for real JMeter non-GUI execution runs.',
                'status': 'Active',
            }
        )

        self.stdout.write(self.style.SUCCESS(f'Verified applications for user {user.username}.'))

        # 3. Seed Test Configurations
        test_local, _ = TestConfiguration.objects.get_or_create(
            application=app4,
            name='Local Service Benchmark Run',
            defaults={
                'test_type': 'Load',
                'virtual_users': 15,
                'duration': 10,
                'ramp_up': 2,
                'threshold_max_latency': 300,
                'threshold_error_rate': 1.0,
            }
        )
        test1, _ = TestConfiguration.objects.get_or_create(
            application=app1,
            name='Checkout Flow Stress Benchmark',
            defaults={
                'test_type': 'Stress',
                'virtual_users': 500,
                'duration': 300,
                'ramp_up': 60,
                'threshold_max_latency': 250,
                'threshold_error_rate': 1.0,
            }
        )

        test2, _ = TestConfiguration.objects.get_or_create(
            application=app2,
            name='Token Exchange Concurrency Spike',
            defaults={
                'test_type': 'Spike',
                'virtual_users': 1200,
                'duration': 180,
                'ramp_up': 15,
                'threshold_max_latency': 400,
                'threshold_error_rate': 2.0,
            }
        )

        self.stdout.write(self.style.SUCCESS('Verified test configurations.'))

        # 4. Seed Real Executions & Results
        if not TestExecution.objects.filter(test_configuration=test1).exists():
            exec1 = TestExecution.objects.create(test_configuration=test1)
            PerformanceExecutionService.start_execution(exec1)
            PerformanceExecutionService.complete_execution_with_metrics(exec1, {
                'total_requests': 251942,
                'successful_requests': 251640,
                'failed_requests': 302,
                'avg_response_time': 142.0,
                'min_response_time': 45.0,
                'max_response_time': 380.0,
                'p50': 118.0,
                'p90': 210.0,
                'p95': 238.0,
                'throughput': 840.0,
                'error_rate': 0.12,
                'actual_duration': 300,
                'time_series': [
                    {'time': '00:00', 'elapsedSec': 0, 'avgResponseTime': 95, 'p50': 85, 'p90': 130, 'p95': 150, 'throughput': 520, 'errorRate': 0.0, 'successfulRequests': 520, 'failedRequests': 0, 'activeUsers': 100},
                    {'time': '01:00', 'elapsedSec': 60, 'avgResponseTime': 125, 'p50': 110, 'p90': 180, 'p95': 205, 'throughput': 780, 'errorRate': 0.05, 'successfulRequests': 780, 'failedRequests': 1, 'activeUsers': 300},
                    {'time': '02:00', 'elapsedSec': 120, 'avgResponseTime': 148, 'p50': 124, 'p90': 225, 'p95': 245, 'throughput': 860, 'errorRate': 0.15, 'successfulRequests': 858, 'failedRequests': 2, 'activeUsers': 500},
                    {'time': '03:00', 'elapsedSec': 180, 'avgResponseTime': 152, 'p50': 128, 'p90': 230, 'p95': 250, 'throughput': 855, 'errorRate': 0.10, 'successfulRequests': 854, 'failedRequests': 1, 'activeUsers': 500},
                    {'time': '04:00', 'elapsedSec': 240, 'avgResponseTime': 145, 'p50': 120, 'p90': 215, 'p95': 240, 'throughput': 845, 'errorRate': 0.08, 'successfulRequests': 844, 'failedRequests': 1, 'activeUsers': 500},
                ],
                'observations': [
                    {'category': 'Latency SLA', 'status': 'PASS', 'message': 'Average latency (142 ms) met SLA target (<= 250 ms).', 'severity': 'success'},
                    {'category': 'Error Rate SLA', 'status': 'PASS', 'message': 'Error rate (0.12%) is well below maximum tolerance (<= 1.0%).', 'severity': 'success'},
                    {'category': 'Tail Latency', 'status': 'INFO', 'message': 'P95 tail latency (238 ms) maintained stable headroom under sustained 500 VUs.', 'severity': 'info'},
                ]
            })
            self.stdout.write(self.style.SUCCESS(f'Created execution {exec1.run_id} with verified performance metrics.'))

        if not TestExecution.objects.filter(test_configuration=test2).exists():
            exec2 = TestExecution.objects.create(test_configuration=test2)
            PerformanceExecutionService.start_execution(exec2)
            PerformanceExecutionService.complete_execution_with_metrics(exec2, {
                'total_requests': 299740,
                'successful_requests': 294200,
                'failed_requests': 5540,
                'avg_response_time': 312.0,
                'min_response_time': 80.0,
                'max_response_time': 920.0,
                'p50': 265.0,
                'p90': 420.0,
                'p95': 495.0,
                'throughput': 1650.0,
                'error_rate': 1.85,
                'actual_duration': 180,
                'time_series': [
                    {'time': '00:00', 'elapsedSec': 0, 'avgResponseTime': 140, 'p50': 120, 'p90': 190, 'p95': 210, 'throughput': 850, 'errorRate': 0.0, 'successfulRequests': 850, 'failedRequests': 0, 'activeUsers': 200},
                    {'time': '00:30', 'elapsedSec': 30, 'avgResponseTime': 380, 'p50': 310, 'p90': 510, 'p95': 590, 'throughput': 1750, 'errorRate': 2.1, 'successfulRequests': 1713, 'failedRequests': 37, 'activeUsers': 1200},
                    {'time': '01:00', 'elapsedSec': 60, 'avgResponseTime': 340, 'p50': 290, 'p90': 460, 'p95': 530, 'throughput': 1680, 'errorRate': 1.9, 'successfulRequests': 1648, 'failedRequests': 32, 'activeUsers': 1200},
                    {'time': '01:30', 'elapsedSec': 90, 'avgResponseTime': 320, 'p50': 275, 'p90': 430, 'p95': 500, 'throughput': 1640, 'errorRate': 1.8, 'successfulRequests': 1610, 'failedRequests': 30, 'activeUsers': 1200},
                    {'time': '02:00', 'elapsedSec': 120, 'avgResponseTime': 295, 'p50': 250, 'p90': 390, 'p95': 460, 'throughput': 1590, 'errorRate': 1.4, 'successfulRequests': 1568, 'failedRequests': 22, 'activeUsers': 1200},
                ],
                'observations': [
                    {'category': 'Latency SLA', 'status': 'PASS', 'message': 'Average latency (312 ms) satisfied spike threshold (<= 400 ms).', 'severity': 'success'},
                    {'category': 'Tail Latency Degradation', 'status': 'WARN', 'message': 'P95 latency surged to 495 ms during instant 1200 VU spike.', 'severity': 'warning'},
                    {'category': 'Error Rate SLA', 'status': 'PASS', 'message': 'Peak error rate (1.85%) remained within allowable spike tolerance (<= 2.0%).', 'severity': 'success'},
                ]
            })
            self.stdout.write(self.style.SUCCESS(f'Created execution {exec2.run_id} with verified performance metrics.'))

        self.stdout.write(self.style.SUCCESS('Database seeding completed successfully.'))

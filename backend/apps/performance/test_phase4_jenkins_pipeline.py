"""
Phase 4 Automated Verification Test Suite
Automated Performance Testing Framework

Verifies:
1. Docker Compose multi-service specification (perf_testing_jenkins, perf_db, perf_backend, perf_testing_network)
2. Jenkinsfile declarative pipeline stages (Stages 1 through 8)
3. Parameterized JMeter .jmx test plan and response code assertions
4. Backend /api/health/ and /api/sample-target/ endpoints
5. Backend health check poller (check_backend_health.py)
6. JMeter non-GUI runner, JTL generation, and Quality Gate integration
"""

import os
import sys
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from django.test import TestCase, Client
from rest_framework import status

from apps.performance.models import TestExecution, PerformanceResult, PerformanceAnalysis

class Phase4JenkinsPipelineTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.base_dir = Path(__file__).resolve().parent.parent.parent.parent
        self.docker_compose_path = self.base_dir / 'devops' / 'docker' / 'docker-compose.yml'
        self.jenkinsfile_path = self.base_dir / 'Jenkinsfile'
        self.jmx_path = self.base_dir / 'devops' / 'jenkins' / 'reports' / 'ci_test_plan.jmx'
        self.health_script = self.base_dir / 'devops' / 'jenkins' / 'check_backend_health.py'
        self.runner_script = self.base_dir / 'devops' / 'jenkins' / 'run_ci_performance_test.py'

    def test_01_docker_compose_configuration(self):
        """Verifies Docker Compose services, network, volumes and health checks."""
        self.assertTrue(self.docker_compose_path.exists(), "devops/docker/docker-compose.yml must exist")
        content = self.docker_compose_path.read_text(encoding='utf-8')

        # Services
        self.assertIn('perf_db', content)
        self.assertIn('perf_backend', content)
        self.assertIn('perf_testing_jenkins', content)

        # Network
        self.assertIn('perf_testing_network', content)

        # Volumes
        self.assertIn('perf_testing_mysql_data', content)

        # Health checks & dependencies
        self.assertIn('mysqladmin ping', content)
        self.assertIn('curl -f http://127.0.0.1:8000/api/health/', content)
        self.assertIn('condition: service_healthy', content)

    def test_02_jenkinsfile_stages_structure(self):
        """Verifies Jenkinsfile implements all 8 required pipeline stages."""
        self.assertTrue(self.jenkinsfile_path.exists(), "Jenkinsfile must exist in repository root")
        content = self.jenkinsfile_path.read_text(encoding='utf-8')

        required_stages = [
            'Stage 1: Checkout',
            'Stage 2: Build and Start Services',
            'Stage 3: Backend Health Check',
            'Stage 4: Performance Testing',
            'Stage 5 & 6',
            'Stage 7: Archive Reports',
            'Stage 8: Cleanup',
        ]
        for stage_name in required_stages:
            self.assertIn(stage_name, content, f"Jenkinsfile missing required stage: {stage_name}")

        # Post actions
        self.assertIn('archiveArtifacts', content)
        self.assertIn('devops/jenkins/reports/**', content)
        self.assertIn('post {', content)
        self.assertIn('always {', content)

    def test_03_jmeter_test_plan_parameterization(self):
        """Verifies template.jmx and ci_test_plan.jmx have parameterized variables and response assertion."""
        template_path = self.base_dir / 'backend' / 'apps' / 'performance' / 'templates' / 'jmeter' / 'template.jmx'
        self.assertTrue(template_path.exists(), "template.jmx must exist")
        template_text = template_path.read_text(encoding='utf-8')

        self.assertIn("${TARGET_HOST}", template_text)
        self.assertIn("${TARGET_PORT}", template_text)
        self.assertIn("${TARGET_PATH}", template_text)
        self.assertIn("${__P(threads", template_text)
        self.assertIn("${__P(duration", template_text)

        # Verify Response Assertion in both template and generated plan
        tree = ET.parse(template_path)
        response_assertions = list(tree.getroot().iter('ResponseAssertion'))
        self.assertTrue(len(response_assertions) >= 1, "JMeter template must include a ResponseAssertion")

        if self.jmx_path.exists():
            plan_tree = ET.parse(self.jmx_path)
            plan_assertions = list(plan_tree.getroot().iter('ResponseAssertion'))
            self.assertTrue(len(plan_assertions) >= 1, "Generated ci_test_plan.jmx must include a ResponseAssertion")

    def test_04_backend_health_check_endpoint(self):
        """Verifies /api/health/ returns HTTP 200 and verified database connection status."""
        response = self.client.get('/api/health/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data.get('status'), 'healthy')
        self.assertIn('database', data)
        self.assertTrue(data['database'].get('connected'))
        self.assertEqual(data['database'].get('status'), 'healthy')

    def test_05_authorized_sample_target_endpoint(self):
        """Verifies /api/sample-target/ returns HTTP 200 with realistic catalog data."""
        response = self.client.get('/api/sample-target/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data.get('status'), 'success')
        self.assertIn('catalog', data)
        self.assertTrue(len(data['catalog']) >= 3)

    def test_06_check_backend_health_script(self):
        """Verifies check_backend_health.py script exists and is syntactically valid."""
        self.assertTrue(self.health_script.exists())
        code = self.health_script.read_text(encoding='utf-8')
        compile(code, str(self.health_script), 'exec')

    def test_07_jmeter_runner_script_structure(self):
        """Verifies run_ci_performance_test.py script exists and references canonical command."""
        self.assertTrue(self.runner_script.exists())
        code = self.runner_script.read_text(encoding='utf-8')
        compile(code, str(self.runner_script), 'exec')
        self.assertIn('evaluate_ci_performance', code)
        self.assertIn('ci_test_result.jtl', code)
        self.assertIn('find_jmeter', code)

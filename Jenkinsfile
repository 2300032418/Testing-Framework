// =============================================================================
// Automated Performance Testing Framework — Enterprise Jenkins CI/CD Pipeline
// Phase 4: CI/CD Pipeline Hardening & Quality Gate Orchestration
// =============================================================================

pipeline {
    agent any

    // Triggers for code push & scheduled polling
    triggers {
        githubPush()
        pollSCM('H/5 * * * *')
    }

    // Configurable Parameters for Performance Benchmarks & SLA Quality Gates
    parameters {
        string(name: 'PERF_VUSERS', defaultValue: '10', description: 'Virtual Users (concurrent threads)')
        string(name: 'PERF_RAMP_UP', defaultValue: '2', description: 'Thread ramp-up time in seconds')
        string(name: 'PERF_DURATION', defaultValue: '10', description: 'Test duration in seconds')
        string(name: 'PERF_MAX_AVG_LATENCY_MS', defaultValue: '500.0', description: 'SLA Quality Gate: Max Average Latency (ms)')
        string(name: 'PERF_MAX_P95_LATENCY_MS', defaultValue: '800.0', description: 'SLA Quality Gate: Max P95 Latency (ms)')
        string(name: 'PERF_MAX_ERROR_RATE_PERCENT', defaultValue: '1.0', description: 'SLA Quality Gate: Max Error Rate (%)')
        string(name: 'PERF_MIN_THROUGHPUT_RPS', defaultValue: '1.0', description: 'SLA Quality Gate: Min Throughput (req/s)')
        booleanParam(name: 'PERF_STRICT_MODE', defaultValue: false, description: 'Strict Mode: Treat WARNING status as Build Failure')
    }

    environment {
        PYTHON_VERSION = '3.12'
        DJANGO_SECRET_KEY = 'ci-ephemeral-test-secret-key-for-jenkins-pipeline'
        PERF_TARGET_HOST = 'backend'
        PERF_TARGET_PORT = '8000'
        PERF_TARGET_PATH = '/api/sample-target/'
        REPORTS_DIR = 'devops/jenkins/reports'
        JTL_FILE = 'devops/jenkins/reports/ci_test_result.jtl'
        JMETER_BIN = '/usr/local/bin/jmeter'
    }

    stages {
        // ---------------------------------------------------------------------
        // Stage 1: Checkout Source Code
        // ---------------------------------------------------------------------
        stage('Stage 1: Checkout') {
            steps {
                echo '=== [Stage 1: Checkout] Checking out latest source code ==='
                checkout scm
                script {
                    if (isUnix()) {
                        sh '''
                            echo "Branch: $(git branch --show-current || echo 'HEAD')"
                            git log -1 --pretty=format:"Commit: %h - %s (%an, %cd)"
                            echo ""
                        '''
                    } else {
                        bat '''
                            git log -1 --pretty=format:"Commit: %%h - %%s (%%an, %%cd)"
                            echo.
                        '''
                    }
                }
            }
        }

        // ---------------------------------------------------------------------
        // Stage 2: Build and Start Services
        // ---------------------------------------------------------------------
        stage('Stage 2: Build and Start Services') {
            steps {
                echo '=== [Stage 2: Build and Start Services] Starting MySQL and Django backend via Docker Compose ==='
                script {
                    if (isUnix()) {
                        sh '''
                            ENV_FILE_PATH=""
                            if [ -f .env ]; then
                                ENV_FILE_PATH=".env"
                            elif [ -n "${PERF_ENV_FILE:-}" ] && [ -f "${PERF_ENV_FILE}" ]; then
                                ENV_FILE_PATH="${PERF_ENV_FILE}"
                            elif [ -z "${DB_PASSWORD:-}" ]; then
                                echo "ERROR: Workspace .env file not found and DB_PASSWORD is not configured (set PERF_ENV_FILE or DB_PASSWORD)."
                                exit 1
                            fi
                            if [ -n "${ENV_FILE_PATH}" ]; then
                                docker-compose --env-file "${ENV_FILE_PATH}" -p testingframework -f devops/docker/docker-compose.yml up -d --build db backend || \
                                docker compose --env-file "${ENV_FILE_PATH}" -p testingframework -f devops/docker/docker-compose.yml up -d --build db backend
                            else
                                docker-compose -p testingframework -f devops/docker/docker-compose.yml up -d --build db backend || \
                                docker compose -p testingframework -f devops/docker/docker-compose.yml up -d --build db backend
                            fi
                        '''
                    } else {
                        bat '''
                            @echo off
                            set "ENV_FILE_PATH="
                            if exist ".env" (
                                set "ENV_FILE_PATH=.env"
                            ) else if defined PERF_ENV_FILE (
                                if exist "%PERF_ENV_FILE%" set "ENV_FILE_PATH=%PERF_ENV_FILE%"
                            )
                            if defined ENV_FILE_PATH (
                                docker-compose --env-file "%ENV_FILE_PATH%" -p testingframework -f devops\\docker\\docker-compose.yml up -d --build db backend || docker compose --env-file "%ENV_FILE_PATH%" -p testingframework -f devops\\docker\\docker-compose.yml up -d --build db backend
                            ) else (
                                if not defined DB_PASSWORD (
                                    echo ERROR: Workspace .env file not found and DB_PASSWORD is not configured.
                                    exit /b 1
                                )
                                docker-compose -p testingframework -f devops\\docker\\docker-compose.yml up -d --build db backend || docker compose -p testingframework -f devops\\docker\\docker-compose.yml up -d --build db backend
                            )
                        '''
                    }
                }
            }
        }

        // ---------------------------------------------------------------------
        // Stage 3: Backend Health Check
        // ---------------------------------------------------------------------
        stage('Stage 3: Backend Health Check') {
            steps {
                echo '=== [Stage 3: Backend Health Check] Verifying backend and MySQL readiness ==='
                script {
                    if (isUnix()) {
                        sh 'python3 devops/jenkins/check_backend_health.py || python devops/jenkins/check_backend_health.py'
                    } else {
                        bat '.\\backend\\venv\\Scripts\\python.exe devops\\jenkins\\check_backend_health.py'
                    }
                }
            }
        }

        // ---------------------------------------------------------------------
        // Stage 4: Performance Testing
        // ---------------------------------------------------------------------
        stage('Stage 4: Performance Testing') {
            steps {
                echo '=== [Stage 4: Performance Testing] Executing Apache JMeter 5.6.3 in Non-GUI Mode ==='
                script {
                    env.PERF_VUSERS = params.PERF_VUSERS ?: '10'
                    env.PERF_RAMP_UP = params.PERF_RAMP_UP ?: '2'
                    env.PERF_DURATION = params.PERF_DURATION ?: '10'
                    env.PERF_MAX_AVG_LATENCY_MS = params.PERF_MAX_AVG_LATENCY_MS ?: '500.0'
                    env.PERF_MAX_P95_LATENCY_MS = params.PERF_MAX_P95_LATENCY_MS ?: '800.0'
                    env.PERF_MAX_ERROR_RATE_PERCENT = params.PERF_MAX_ERROR_RATE_PERCENT ?: '1.0'
                    env.PERF_MIN_THROUGHPUT_RPS = params.PERF_MIN_THROUGHPUT_RPS ?: '1.0'
                    env.PERF_STRICT_MODE = params.PERF_STRICT_MODE ? 'true' : 'false'

                    if (isUnix()) {
                        sh 'python3 devops/jenkins/run_ci_performance_test.py || python devops/jenkins/run_ci_performance_test.py'
                    } else {
                        bat '.\\backend\\venv\\Scripts\\python.exe devops\\jenkins\\run_ci_performance_test.py'
                    }
                }
            }
        }

        // ---------------------------------------------------------------------
        // Stage 5 & 6: Intelligent Analysis & Quality Gate Verdict
        // ---------------------------------------------------------------------
        stage('Stage 5 & 6: Intelligent Analysis & Quality Gate') {
            steps {
                echo '=== [Stage 5 & 6] Inspecting Quality Gate Verdict and Analysis Summary ==='
                script {
                    def summaryFile = "devops/jenkins/reports/performance_summary.json"
                    if (fileExists(summaryFile)) {
                        def status = 'UNKNOWN'
                        def isPassed = 'false'
                        if (isUnix()) {
                            status = sh(
                                script: "python3 -c \"import json; print(json.load(open('${summaryFile}')).get('overall_status', 'UNKNOWN'))\"",
                                returnStdout: true
                            ).trim()
                            isPassed = sh(
                                script: "python3 -c \"import json; print(str(json.load(open('${summaryFile}')).get('is_passed', False)).lower())\"",
                                returnStdout: true
                            ).trim()
                        } else {
                            status = bat(
                                script: "@.\\backend\\venv\\Scripts\\python.exe -c \"import json; print(json.load(open('${summaryFile}')).get('overall_status', 'UNKNOWN'))\"",
                                returnStdout: true
                            ).trim()
                            isPassed = bat(
                                script: "@.\\backend\\venv\\Scripts\\python.exe -c \"import json; print(str(json.load(open('${summaryFile}')).get('is_passed', False)).lower())\"",
                                returnStdout: true
                            ).trim()
                        }

                        echo "=================================================================="
                        echo " Quality Gate Evaluation Summary"
                        echo " Overall Diagnostic Status: [${status}]"
                        echo " Meets SLA Thresholds:      [${isPassed}]"
                        echo "=================================================================="

                        if (status == 'CRITICAL') {
                            currentBuild.result = 'FAILURE'
                            error("❌ Quality Gate Violation: Critical performance degradation detected!")
                        } else if (status == 'WARNING') {
                            if (params.PERF_STRICT_MODE) {
                                currentBuild.result = 'FAILURE'
                                error("❌ Quality Gate Violation (Strict Mode): Performance warnings detected!")
                            } else {
                                currentBuild.result = 'UNSTABLE'
                                echo "⚠️ Quality Gate Warning: Moderate latency or throughput issues detected (Build UNSTABLE)."
                            }
                        } else if (status == 'HEALTHY') {
                            echo "✅ Quality Gate Passed: All performance benchmarks within SLAs."
                        }
                    } else {
                        echo "⚠️ Warning: performance_summary.json not found. Retaining command exit code status."
                    }
                }
            }
        }
    }

    // -------------------------------------------------------------------------
    // Stages 7 & 8: Archive Reports & Safe Cleanup (Always Executed)
    // -------------------------------------------------------------------------
    post {
        always {
            // Stage 7: Archive Reports
            echo '=== [Stage 7: Archive Reports] Archiving performance telemetry, reports, and logs ==='
            archiveArtifacts artifacts: 'devops/jenkins/reports/**', fingerprint: true, allowEmptyArchive: true

            // Stage 8: Safe Cleanup
            echo '=== [Stage 8: Cleanup] Stopping temporary test containers while preserving MySQL volume ==='
            script {
                if (isUnix()) {
                    sh '''
                        ENV_FILE_PATH=""
                        if [ -f .env ]; then
                            ENV_FILE_PATH=".env"
                        elif [ -n "${PERF_ENV_FILE:-}" ] && [ -f "${PERF_ENV_FILE}" ]; then
                            ENV_FILE_PATH="${PERF_ENV_FILE}"
                        fi
                        if [ -n "${ENV_FILE_PATH}" ]; then
                            docker-compose --env-file "${ENV_FILE_PATH}" -p testingframework -f devops/docker/docker-compose.yml stop backend || \
                            docker compose --env-file "${ENV_FILE_PATH}" -p testingframework -f devops/docker/docker-compose.yml stop backend || true
                        else
                            docker-compose -p testingframework -f devops/docker/docker-compose.yml stop backend || \
                            docker compose -p testingframework -f devops/docker/docker-compose.yml stop backend || true
                        fi
                    '''
                } else {
                    bat '''
                        @echo off
                        set "ENV_FILE_PATH="
                        if exist ".env" (
                            set "ENV_FILE_PATH=.env"
                        ) else if defined PERF_ENV_FILE (
                            if exist "%PERF_ENV_FILE%" set "ENV_FILE_PATH=%PERF_ENV_FILE%"
                        )
                        if defined ENV_FILE_PATH (
                            docker-compose --env-file "%ENV_FILE_PATH%" -p testingframework -f devops\\docker\\docker-compose.yml stop backend || docker compose --env-file "%ENV_FILE_PATH%" -p testingframework -f devops\\docker\\docker-compose.yml stop backend || echo Cleanup completed
                        ) else (
                            docker-compose -p testingframework -f devops\\docker\\docker-compose.yml stop backend || docker compose -p testingframework -f devops\\docker\\docker-compose.yml stop backend || echo Cleanup completed
                        )
                    '''
                }
            }
        }
        success {
            echo '================================================================='
            echo ' 🎉 PIPELINE SUCCESS: All services, benchmarks, and SLAs passed! '
            echo '================================================================='
        }
        unstable {
            echo '================================================================='
            echo ' ⚠️ PIPELINE UNSTABLE: Benchmark completed with performance warnings.'
            echo '================================================================='
        }
        failure {
            echo '================================================================='
            echo ' ❌ PIPELINE FAILED: Service startup, JMeter, or Quality Gate error!'
            echo '================================================================='
        }
    }
}

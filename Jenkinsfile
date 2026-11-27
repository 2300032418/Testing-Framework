// =============================================================================
// Automated Performance Testing Framework — Enterprise Jenkins CI/CD Pipeline
// (Mirrored to repository root for automatic Jenkins multibranch detection)
// =============================================================================

pipeline {
    agent any

    // Triggers for code push & scheduled polling
    triggers {
        githubPush()
        pollSCM('H/5 * * * *')
    }

    // Parameters for manual execution overrides
    parameters {
        string(name: 'PERF_VUSERS', defaultValue: '10', description: 'Number of Virtual Users for CI Performance Test')
        string(name: 'PERF_DURATION', defaultValue: '10', description: 'Duration in seconds for CI Performance Test')
        string(name: 'PERF_MAX_AVG_LATENCY_MS', defaultValue: '500.0', description: 'SLA Quality Gate: Maximum Average Latency (ms)')
        string(name: 'PERF_MAX_P95_LATENCY_MS', defaultValue: '800.0', description: 'SLA Quality Gate: Maximum P95 Latency (ms)')
        string(name: 'PERF_MAX_ERROR_RATE_PERCENT', defaultValue: '1.0', description: 'SLA Quality Gate: Maximum Error Rate (%)')
    }

    environment {
        PYTHON_VERSION = '3.12'
        NODE_VERSION = '20'
        PERF_TARGET_HOST = 'backend'
        PERF_TARGET_PORT = '8000'
        PERF_TARGET_PATH = '/api/sample-target/'
        GIT_CREDENTIALS_ID = 'github-ci-credentials'
        // Explicit JMeter path for Linux Jenkins container (bypasses find_jmeter() OS detection)
        JMETER_BIN = '/usr/local/bin/jmeter'
    }

    stages {
        stage('Stage 1: Checkout Source Code') {
            steps {
                echo '=== [Stage 1] Checking out source repository ==='
                checkout scm
                script {
                    if (isUnix()) {
                        sh 'git log -1 --stat'
                    } else {
                        bat 'git log -1 --stat'
                    }
                }
            }
        }

        stage('Stage 2: Install Backend Dependencies') {
            steps {
                echo '=== [Stage 2] Preparing Python Virtual Environment & Dependencies ==='
                dir('backend') {
                    script {
                        if (isUnix()) {
                            sh '''
                                python3 -m venv venv || python -m venv venv
                                . venv/bin/activate
                                pip install --upgrade pip
                                pip install -r requirements.txt
                            '''
                        } else {
                            bat '''
                                if not exist venv (python -m venv venv)
                                call venv\\Scripts\\activate.bat
                                python -m pip install --upgrade pip
                                pip install -r requirements.txt
                            '''
                        }
                    }
                }
            }
        }

        stage('Stage 3: Run Backend Tests') {
            steps {
                echo '=== [Stage 3] Executing Django Unit Tests & Validation Check ==='
                dir('backend') {
                    script {
                        if (isUnix()) {
                            sh '''
                                . venv/bin/activate
                                python manage.py check
                                python manage.py test apps.performance.test_calculations --noinput
                                python manage.py test apps.performance.tests --noinput
                            '''
                        } else {
                            bat '''
                                call venv\\Scripts\\activate.bat
                                python manage.py check
                                python manage.py test apps.performance.test_calculations --noinput
                                python manage.py test apps.performance.tests --noinput
                            '''
                        }
                    }
                }
            }
        }

        stage('Stage 4: Install Frontend Dependencies') {
            steps {
                echo '=== [Stage 4] Installing React NPM Packages ==='
                dir('frontend') {
                    script {
                        if (isUnix()) {
                            sh 'npm ci --prefer-offline || npm install'
                        } else {
                            bat 'npm ci --prefer-offline || npm install'
                        }
                    }
                }
            }
        }

        stage('Stage 5: Build Frontend') {
            steps {
                echo '=== [Stage 5] Compiling Production Vite SPA Assets ==='
                dir('frontend') {
                    script {
                        if (isUnix()) {
                            sh 'npm run build'
                        } else {
                            bat 'npm run build'
                        }
                    }
                }
            }
        }

        stage('Stage 6: Build Docker Images') {
            steps {
                echo '=== [Stage 6] Building Containerized Images ==='
                script {
                    if (isUnix()) {
                        sh 'docker-compose build || docker compose build'
                    } else {
                        bat 'docker-compose build || docker compose build'
                    }
                }
            }
        }

        stage('Stage 7: Run Authorized Performance Tests') {
            steps {
                echo '=== [Stage 7] Running Non-GUI JMeter Benchmark & Evaluating SLA Quality Gates ==='
                script {
                    env.PERF_VUSERS = params.PERF_VUSERS ?: '10'
                    env.PERF_DURATION = params.PERF_DURATION ?: '10'
                    env.PERF_MAX_AVG_LATENCY_MS = params.PERF_MAX_AVG_LATENCY_MS ?: '500.0'
                    env.PERF_MAX_P95_LATENCY_MS = params.PERF_MAX_P95_LATENCY_MS ?: '800.0'
                    env.PERF_MAX_ERROR_RATE_PERCENT = params.PERF_MAX_ERROR_RATE_PERCENT ?: '1.0'

                    if (isUnix()) {
                        sh '''
                            python3 devops/jenkins/run_ci_performance_test.py
                            python3 devops/jenkins/evaluate_thresholds.py
                        '''
                    } else {
                        bat '''
                            .\\backend\\venv\\Scripts\\python.exe devops\\jenkins\\run_ci_performance_test.py
                            .\\backend\\venv\\Scripts\\python.exe devops\\jenkins\\evaluate_thresholds.py
                        '''
                    }
                }
            }
        }

        stage('Stage 8: Archive Test Results & Reports') {
            steps {
                echo '=== [Stage 8] Archiving Artifacts, Telemetry, and Reports ==='
                archiveArtifacts artifacts: 'devops/jenkins/reports/**', fingerprint: true, allowEmptyArchive: false
                script {
                    try {
                        publishHTML([
                            allowMissing: false,
                            alwaysLinkToLastBuild: true,
                            keepAll: true,
                            reportDir: 'devops/jenkins/reports',
                            reportFiles: 'performance_report.html',
                            reportName: 'Performance Benchmark Report',
                            reportTitles: 'Automated Performance Test Results'
                        ])
                    } catch (Exception e) {
                        echo "[INFO] publishHTML plugin not active; reports safely archived in artifacts."
                    }
                }
            }
        }
    }

    post {
        success {
            echo '================================================================='
            echo ' 🎉 PIPELINE SUCCESS: All unit tests, builds, and SLAs passed!   '
            echo '================================================================='
        }
        failure {
            echo '================================================================='
            echo ' ❌ PIPELINE FAILED: Build error or Performance Quality Gate violation!'
            echo '================================================================='
        }
        always {
            echo '=== Pipeline Execution Completed. Archiving logs. ==='
        }
    }
}

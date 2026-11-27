# Jenkins CI/CD Pipeline Integration & Setup Guide

This guide provides end-to-end instructions for connecting your GitHub repository to Jenkins, running Jenkins via Docker or Windows natively, configuring pipeline stages, managing credentials securely, and enforcing performance SLA quality gates.

---

## 1. Pipeline Architecture & Workflow

```
[ Developer Git Push ]
        │
        ▼
[ GitHub Repository ] ──── (Webhook / SCM Polling) ────► [ Jenkins Controller ]
                                                                 │
    ┌────────────────────────────────────────────────────────────┴───────────────────────────────────────┐
    │                                 8-Stage Declarative Pipeline Execution                             │
    │                                                                                                    │
    │  [Stage 1: Checkout Source]                                                                        │
    │       │                                                                                            │
    │       ▼                                                                                            │
    │  [Stage 2: Install Backend Deps] ──► Python 3.12 Virtualenv, pip install requirements              │
    │       │                                                                                            │
    │       ▼                                                                                            │
    │  [Stage 3: Run Backend Tests]    ──► Django checks, Unit tests, Metric calculations                │
    │       │                                                                                            │
    │       ▼                                                                                            │
    │  [Stage 4: Install Frontend Deps]──► Node.js 20, npm ci / npm install                              │
    │       │                                                                                            │
    │       ▼                                                                                            │
    │  [Stage 5: Build Frontend]       ──► Vite production build (dist/ assets)                          │
    │       │                                                                                            │
    │       ▼                                                                                            │
    │  [Stage 6: Build Docker Images]  ──► Docker Compose container image compilation                    │
    │       │                                                                                            │
    │       ▼                                                                                            │
    │  [Stage 7: Performance Benchmark]──► Non-GUI Apache JMeter against controlled target               │
    │       │                              ├── Calculates NIST Type-7 percentiles (P50, P90, P95)        │
    │       │                              └── Evaluates SLA Gates (Avg Latency, P95, Error Rate)        │
    │       │                                  [PASS] ──► Continue to Stage 8                            │
    │       │                                  [FAIL] ──► Abort Build (Exit 1)                           │
    │       ▼                                                                                            │
    │  [Stage 8: Archive Artifacts]    ──► JTL files, JSON summaries, HTML Performance Reports           │
    └────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Option A: Run Jenkins in Docker (Recommended)

A pre-configured Docker Compose file is provided in `devops/jenkins/docker-compose.jenkins.yml`.

### Start Jenkins Controller:
```cmd
cd "C:\Users\lalit\OneDrive\Desktop\Testing Framework"
docker-compose -f devops/jenkins/docker-compose.jenkins.yml up -d
```

### Retrieve Initial Admin Password:
```cmd
docker exec -it perf_testing_jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

### Access Jenkins Dashboard:
Open your browser at: **[http://localhost:8085](http://localhost:8085)**
1. Paste the administrator password.
2. Select **"Install suggested plugins"** (installs Git, Pipeline, Credentials, etc.).
3. Create your admin user account.

---

## 3. Option B: Run Jenkins Natively on Windows

1. Download the **Jenkins Windows Installer (.msi)** from [https://www.jenkins.io/download/](https://www.jenkins.io/download/).
2. Ensure **Java 17 or Java 21** (JDK) is installed and `JAVA_HOME` is set.
3. Complete the installation wizard. Jenkins will start as a Windows Service at **`http://localhost:8080`**.

---

## 4. Connecting Your GitHub Repository to Jenkins

### Step 1: Configure Credentials in Jenkins (Never Expose Secrets)
1. Go to **Jenkins Dashboard** ➔ **Manage Jenkins** ➔ **Credentials** ➔ **System** ➔ **Global credentials (unrestricted)**.
2. Click **Add Credentials**:
   - **Kind:** *Username with password* (or *Secret text* for Personal Access Tokens).
   - **Username:** Your GitHub username.
   - **Password:** GitHub Personal Access Token (classic with `repo` scope).
   - **ID:** `github-ci-credentials` *(Must match the `GIT_CREDENTIALS_ID` in Jenkinsfile)*.
   - **Description:** GitHub CI Token for Automated Testing Framework.
3. Click **Create**.

### Step 2: Create the Pipeline Job
1. From the Jenkins Home screen, click **New Item**.
2. Enter Name: `performance-testing-framework-pipeline`.
3. Select **Pipeline** and click **OK**.
4. In the **Build Triggers** section:
   - Check **GitHub hook trigger for GITScm polling**.
   - Check **Poll SCM** and set Schedule to: `H/5 * * * *` (polls every 5 minutes as fallback).
5. In the **Pipeline** section:
   - **Definition:** *Pipeline script from SCM*.
   - **SCM:** *Git*.
   - **Repository URL:** `https://github.com/2300032418/Testing-Framework.git`.
   - **Credentials:** Select `github-ci-credentials`.
   - **Branches to build:** `*/main` or `*/master`.
   - **Script Path:** `Jenkinsfile`.
6. Click **Save**.

### Step 3: Configure GitHub Webhook (Automatic Trigger on Git Push)
1. Go to your repository on **GitHub.com**.
2. Navigate to **Settings** ➔ **Webhooks** ➔ **Add webhook**.
3. Set **Payload URL:** `http://<your-jenkins-public-ip-or-ngrok>:8085/github-webhook/`.
4. Set **Content type:** `application/json`.
5. Which events would you like to trigger this webhook? Select **Just the push event**.
6. Click **Add webhook**.

---

## 5. Performance SLA Quality Gate Criteria

The pipeline automatically evaluates performance metrics in **Stage 7**. If any SLA threshold is violated, the build is marked as **FAILED**:

| SLA Metric | Default Threshold | Environment Variable Override | Status on Violation |
| :--- | :--- | :--- | :--- |
| **Average Response Time** | `<= 500 ms` | `PERF_MAX_AVG_LATENCY_MS` | ❌ Build Failed |
| **P95 Latency** | `<= 800 ms` | `PERF_MAX_P95_LATENCY_MS` | ❌ Build Failed |
| **Error Rate** | `<= 1.0 %` | `PERF_MAX_ERROR_RATE_PERCENT` | ❌ Build Failed |
| **Throughput** | `>= 1.0 req/s` | `PERF_MIN_THROUGHPUT_RPS` | ❌ Build Failed |

You can override these thresholds dynamically per build using the Jenkins **"Build with Parameters"** interface.

---

## 6. Accessing Archived Test Reports

After each build finishes:
1. Click on the specific **Build Number** (e.g. `#1`).
2. Under **Build Artifacts**, browse:
   - `ci_test_result.jtl`: Raw JMeter CSV telemetry.
   - `performance_summary.json`: Calculated percentiles, throughput, and error rates.
   - `performance_report.html`: Interactive HTML performance scorecard.
   - `jmeter_ci.log`: Standard output and execution engine diagnostics.
3. Click on **Performance Benchmark Report** in the sidebar to view the rendered HTML dashboard.

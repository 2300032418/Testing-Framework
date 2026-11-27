# Prometheus & Grafana Monitoring and Observability Guide

This guide documents the real-time metrics collection, time-series analysis, and dashboard visualization architecture integrated into the **Automated Performance Testing Framework**.

---

## 1. Monitoring Architecture Overview

```
                                [ Apache JMeter Non-GUI ]
                                            │
                                            │ (Generates load & measures client latency)
                                            ▼
                          +───────────────────────────────────+
                          |   Django REST Framework Backend   |
                          |      - Port: 8000                 |
                          |      - Endpoint: /api/metrics/    |
                          +─────────────────┬─────────────────+
                                            │
                  HTTP Scrape (/api/metrics/) every 5s
                                            │
                                            ▼
                          +───────────────────────────────────+
                          |        Prometheus Server          |
                          |      - Port: 9090                 |
                          |      - Scrape Interval: 5s        |
                          |      - Volume: prometheus_data    |
                          +─────────────────┬─────────────────+
                                            │
                             PromQL Query Proxy (Port 9090)
                                            │
                                            ▼
                          +───────────────────────────────────+
                          |        Grafana Dashboard          |
                          |      - Port: 3000                 |
                          |      - Auto-Provisioned Datasource|
                          |      - Pre-built 6-Panel Dashboard|
                          +───────────────────────────────────+
```

---

## 2. How Server Monitoring Complements JMeter Performance Testing

A critical engineering principle in performance engineering is the distinction between **Client-Side** and **Server-Side** observability:

| Attribute | Apache JMeter (Client-Side Testing) | Prometheus + Grafana (Server-Side Monitoring) |
| :--- | :--- | :--- |
| **Perspective** | **Outside-In**: Simulates end-user traffic. | **Inside-Out**: Observes internal system health. |
| **What It Measures** | Response times, client-side HTTP errors, connection timeouts, and requested throughput. | CPU core saturation, RAM leaks, JVM/Python memory fragmentation, thread starvation, and DB connections. |
| **The "Why" Factor** | Tells you **THAT** a test failed or slowed down (e.g. "Response time spiked to 3,500ms at 500 virtual users"). | Tells you **WHY** it slowed down (e.g. "Backend CPU hit 100% and garbage collection paused for 2.8s"). |
| **Bottleneck Pinpointing** | Cannot distinguish between network latency, database wait times, or code inefficiencies. | Directly highlights whether the constraint is CPU, memory pressure, or database lock contention. |

**The Synergy:** When combined, engineers correlate JMeter throughput ramp-ups directly against CPU/RAM spikes in Grafana to find the exact saturation breakpoint of the application.

---

## 3. Pre-Configured Grafana Panels (The 6 Core Dashboards)

The Grafana dashboard (`perf-testing-observability`) is auto-provisioned upon startup with the following 6 panels:

### Panel 1: CPU Usage
- **Purpose:** Tracks real-time CPU saturation of both the overall host/node and the isolated Django backend process.
- **PromQL Expressions:**
  - `system_cpu_usage_percent` (Host System CPU %)
  - `process_cpu_usage_percent` (Django Process CPU %)

### Panel 2: Memory Usage
- **Purpose:** Monitors physical RAM usage and identifies memory leaks during extended stress tests.
- **PromQL Expressions:**
  - `system_memory_usage_percent` (Host System RAM %)
  - `process_memory_rss_bytes / 1024 / 1024` (Django Process Resident Set Size in MB)

### Panel 3: Application Request Rate
- **Purpose:** Visualizes real-time throughput per REST endpoint and aggregate incoming traffic.
- **PromQL Expressions:**
  - `sum(rate(django_http_requests_total[30s])) by (method, handler)` (Throughput grouped by endpoint)
  - `sum(rate(django_http_requests_total[30s]))` (Total HTTP Requests / Second)

### Panel 4: Application Response Time (Latency)
- **Purpose:** Measures server-side processing latency including average and 95th-percentile (P95) boundaries.
- **PromQL Expressions:**
  - `(rate(django_http_request_duration_seconds_sum[30s]) / rate(django_http_request_duration_seconds_count[30s])) * 1000` (Average response time in ms)
  - `histogram_quantile(0.95, sum(rate(django_http_request_duration_seconds_bucket[1m])) by (le)) * 1000` (P95 response time in ms)

### Panel 5: Error Rate
- **Purpose:** Detects HTTP 4xx and 5xx failures under increasing load.
- **PromQL Expressions:**
  - `(sum(rate(django_http_requests_total{status=~"[45].."}[30s])) / sum(rate(django_http_requests_total[30s]))) * 100` (Live HTTP Error Rate %)
  - `perf_test_last_execution_error_rate_percent` (JMeter Test Error Rate %)

### Panel 6: Test Execution Status
- **Purpose:** Real-time summary cards displaying active virtual users and recent JMeter test duration, throughput, and latency.
- **PromQL Expressions:**
  - `perf_test_active_virtual_users` (Live virtual users generating load)
  - `perf_test_last_execution_throughput_rps` (Last JMeter throughput in req/s)
  - `perf_test_last_execution_avg_response_time_ms` (Last JMeter average latency)

---

## 4. How to Start Prometheus and Grafana on Windows

### Command (Run from project root):
```cmd
cd "C:\Users\lalit\OneDrive\Desktop\Testing Framework"
docker-compose -f devops/monitoring/docker-compose.monitoring.yml up -d
```

### Access URLs:
- **Prometheus UI & Targets:** [http://localhost:9090](http://localhost:9090)
  - Navigate to **Status ➔ Targets** to verify `django-backend` shows `UP`.
- **Grafana Dashboards:** [http://localhost:3000](http://localhost:3000)
  - **Login:** Username `admin` / Password `admin` (or anonymous viewer access enabled).
  - Navigate to **Dashboards ➔ Observability ➔ Automated Performance Testing Framework**.

---

## 5. Live Telemetry Verification Command

To verify that the backend is streaming live Prometheus telemetry directly from your terminal:

```cmd
curl http://localhost:8000/api/metrics/
```

Expected output begins with:
```text
# HELP system_cpu_usage_percent Current host CPU utilization percentage across all cores
# TYPE system_cpu_usage_percent gauge
system_cpu_usage_percent 12.4
# HELP system_memory_usage_percent Current host RAM utilization percentage
# TYPE system_memory_usage_percent gauge
system_memory_usage_percent 64.1
# HELP django_http_requests_total Total count of HTTP requests processed by Django backend
# TYPE django_http_requests_total counter
django_http_requests_total{handler="/api/sample-target/",method="GET",status="200"} 412.0
```

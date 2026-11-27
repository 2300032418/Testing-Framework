"""
Jenkins CI/CD Performance Threshold Evaluator
Evaluates measured performance test metrics against quality gates / SLAs.
Marks the build as failed (exit code 1) when configured performance criteria are violated.
"""
import os
import sys
import json
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent / 'reports'
SUMMARY_JSON = REPORTS_DIR / 'performance_summary.json'

# SLA Quality Gate Thresholds (configurable via Environment Variables in Jenkins)
MAX_AVG_RESPONSE_TIME_MS = float(os.getenv('PERF_MAX_AVG_LATENCY_MS', '500.0'))
MAX_P95_RESPONSE_TIME_MS = float(os.getenv('PERF_MAX_P95_LATENCY_MS', '800.0'))
MAX_ERROR_RATE_PERCENT   = float(os.getenv('PERF_MAX_ERROR_RATE_PERCENT', '1.0'))
MIN_THROUGHPUT_RPS       = float(os.getenv('PERF_MIN_THROUGHPUT_RPS', '1.0'))

def evaluate_thresholds():
    print("==================================================================")
    print(" Jenkins CI/CD Performance SLA Threshold Gate Evaluation          ")
    print("==================================================================")

    if not SUMMARY_JSON.exists():
        print(f"[FAIL] Metrics file not found at: {SUMMARY_JSON}")
        sys.exit(1)

    with open(SUMMARY_JSON, 'r', encoding='utf-8') as f:
        metrics = json.load(f)

    avg_latency = float(metrics.get('avg_response_time_ms', 0.0))
    p95_latency = float(metrics.get('p95_response_time_ms', 0.0))
    error_rate  = float(metrics.get('error_rate_percent', 0.0))
    throughput  = float(metrics.get('throughput_rps', 0.0))

    # Evaluate criteria
    violations = []

    # 1. Average Response Time
    if avg_latency > MAX_AVG_RESPONSE_TIME_MS:
        violations.append(
            f"Average Response Time ({avg_latency} ms) EXCEEDED SLA limit ({MAX_AVG_RESPONSE_TIME_MS} ms)"
        )

    # 2. P95 Response Time
    if p95_latency > MAX_P95_RESPONSE_TIME_MS:
        violations.append(
            f"P95 Response Time ({p95_latency} ms) EXCEEDED SLA limit ({MAX_P95_RESPONSE_TIME_MS} ms)"
        )

    # 3. Error Rate
    if error_rate > MAX_ERROR_RATE_PERCENT:
        violations.append(
            f"Error Rate ({error_rate}%) EXCEEDED SLA limit ({MAX_ERROR_RATE_PERCENT}%)"
        )

    # 4. Throughput
    if throughput < MIN_THROUGHPUT_RPS:
        violations.append(
            f"Throughput ({throughput} req/s) BELOW required minimum ({MIN_THROUGHPUT_RPS} req/s)"
        )

    # Display Scorecard
    print(f"{'METRIC':<30} | {'MEASURED':<15} | {'THRESHOLD / SLA':<20} | {'STATUS'}")
    print("-" * 80)

    avg_status = "PASS" if avg_latency <= MAX_AVG_RESPONSE_TIME_MS else "FAIL"
    p95_status = "PASS" if p95_latency <= MAX_P95_RESPONSE_TIME_MS else "FAIL"
    err_status = "PASS" if error_rate <= MAX_ERROR_RATE_PERCENT else "FAIL"
    tps_status = "PASS" if throughput >= MIN_THROUGHPUT_RPS else "FAIL"

    print(f"{'Average Latency':<30} | {avg_latency:<12} ms | {'<=' + str(MAX_AVG_RESPONSE_TIME_MS) + ' ms':<20} | [{avg_status}]")
    print(f"{'P95 Latency':<30} | {p95_latency:<12} ms | {'<=' + str(MAX_P95_RESPONSE_TIME_MS) + ' ms':<20} | [{p95_status}]")
    print(f"{'Error Rate':<30} | {error_rate:<12} %  | {'<=' + str(MAX_ERROR_RATE_PERCENT) + ' %':<20} | [{err_status}]")
    print(f"{'Throughput':<30} | {throughput:<12} rps | {'>=' + str(MIN_THROUGHPUT_RPS) + ' rps':<20} | [{tps_status}]")
    print("-" * 80)

    if violations:
        print("\n❌ BUILD FAILED: Performance quality gate violated!")
        for v in violations:
            print(f"  - {v}")
        print("\nExiting with return code 1 to abort Jenkins pipeline.")
        sys.exit(1)
    else:
        print("\n✅ BUILD PASSED: All performance benchmarks satisfied configured SLAs.")
        sys.exit(0)

if __name__ == '__main__':
    evaluate_thresholds()

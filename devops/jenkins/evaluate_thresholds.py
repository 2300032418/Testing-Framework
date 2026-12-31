"""
Jenkins CI/CD Performance Threshold Evaluator (Compatibility Layer)
Automated Performance Testing Framework - Phase 4

Redirects evaluation to the canonical Phase 3 management command:
manage.py evaluate_ci_performance
"""
import os
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = BASE_DIR / 'backend'
REPORTS_DIR = Path(__file__).resolve().parent / 'reports'
RESULT_JTL = REPORTS_DIR / 'ci_test_result.jtl'

def main():
    if not RESULT_JTL.exists():
        print(f"[ERROR] JTL results file not found at: {RESULT_JTL}")
        sys.exit(1)

    python_bin = sys.executable
    if os.name == 'nt':
        venv_py = BACKEND_DIR / 'venv' / 'Scripts' / 'python.exe'
        if venv_py.exists():
            python_bin = str(venv_py)

    manage_py = BACKEND_DIR / 'manage.py'

    max_avg = os.getenv('PERF_MAX_AVG_LATENCY_MS', '500.0')
    max_p95 = os.getenv('PERF_MAX_P95_LATENCY_MS', '800.0')
    max_error = os.getenv('PERF_MAX_ERROR_RATE_PERCENT', '1.0')
    min_tp = os.getenv('PERF_MIN_THROUGHPUT_RPS', '1.0')
    vusers = os.getenv('PERF_VUSERS', '10')
    duration = os.getenv('PERF_DURATION', '10')
    strict = os.getenv('PERF_STRICT_MODE', 'false').lower() in ('true', '1', 'yes')

    cmd = [
        python_bin, str(manage_py), 'evaluate_ci_performance',
        '--jtl', str(RESULT_JTL),
        '--vusers', str(vusers),
        '--duration', str(duration),
        '--max-avg', str(max_avg),
        '--max-p95', str(max_p95),
        '--max-error', str(max_error),
        '--min-throughput', str(min_tp),
        '--out-dir', str(REPORTS_DIR)
    ]
    if strict:
        cmd.append('--strict')

    proc = subprocess.run(cmd)
    sys.exit(proc.returncode)

if __name__ == '__main__':
    main()

"""
CI/CD Automated Performance Test Runner for Jenkins Pipeline
Automated Performance Testing Framework - Phase 4

Orchestrates:
1. Verification of authorized target endpoint (e.g. /api/sample-target/)
2. Parameterized Apache JMeter 5.6.3 execution in non-GUI mode
3. Real JTL telemetry capture (ci_test_result.jtl) and execution logs (jmeter_ci.log)
4. Canonical SLA Evaluation via Phase 3 evaluate_ci_performance management command
5. Quality Gate enforcement (HEALTHY=0, WARNING=0 [or 1 in strict mode], CRITICAL=1)
"""

import os
import sys
import shutil
import tempfile
import subprocess
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = BASE_DIR / 'backend'
REPORTS_DIR = BASE_DIR / 'devops' / 'jenkins' / 'reports'
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

TEMPLATE_JMX = REPORTS_DIR / 'ci_test_plan.jmx'
if not TEMPLATE_JMX.exists():
    TEMPLATE_JMX = BACKEND_DIR / 'apps' / 'performance' / 'templates' / 'jmeter' / 'template.jmx'

RESULT_JTL = REPORTS_DIR / 'ci_test_result.jtl'
LOG_FILE = REPORTS_DIR / 'jmeter_ci.log'
SUMMARY_JSON = REPORTS_DIR / 'performance_summary.json'
HTML_REPORT = REPORTS_DIR / 'performance_report.html'

# Configuration from environment with safe boundaries
TARGET_HOST = os.getenv('PERF_TARGET_HOST', 'localhost')
TARGET_PORT = os.getenv('PERF_TARGET_PORT', '8000')
TARGET_PATH = os.getenv('PERF_TARGET_PATH', '/api/sample-target/')
VUSERS = max(1, min(int(os.getenv('PERF_VUSERS', '10')), 500))
RAMP_UP = max(1, int(os.getenv('PERF_RAMP_UP', '2')))
DURATION = max(1, min(int(os.getenv('PERF_DURATION', '10')), 300))

# SLA Quality Gate parameters
MAX_AVG_LATENCY = float(os.getenv('PERF_MAX_AVG_LATENCY_MS', '500.0'))
MAX_P95_LATENCY = float(os.getenv('PERF_MAX_P95_LATENCY_MS', '800.0'))
MAX_ERROR_RATE = float(os.getenv('PERF_MAX_ERROR_RATE_PERCENT', '1.0'))
MIN_THROUGHPUT = float(os.getenv('PERF_MIN_THROUGHPUT_RPS', '1.0'))
STRICT_MODE = os.getenv('PERF_STRICT_MODE', 'false').lower() in ('true', '1', 'yes')

def find_jmeter() -> str:
    """Locate JMeter binary across environment, local directory, and PATH."""
    env_jmeter = os.getenv('JMETER_BIN')
    if env_jmeter and Path(env_jmeter).exists():
        return env_jmeter

    # POSIX / Linux container environment
    if os.name != 'nt':
        sys_jmeter = shutil.which('jmeter')
        if sys_jmeter:
            return sys_jmeter
        for opt_path in ('/opt/jmeter/bin/jmeter', '/usr/local/bin/jmeter'):
            if Path(opt_path).exists():
                return opt_path
        local_sh = BASE_DIR / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter'
        if local_sh.exists():
            try:
                os.chmod(local_sh, 0o755)
            except Exception:
                pass
            return str(local_sh)

    # Windows environment
    local_bat = BASE_DIR / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter.bat'
    if local_bat.exists():
        return str(local_bat)

    sys_jmeter = shutil.which('jmeter.bat') or shutil.which('jmeter')
    if sys_jmeter:
        return sys_jmeter

    return 'jmeter'

def find_python() -> str:
    """Locate the Python executable."""
    if os.name == 'nt':
        venv_py = BACKEND_DIR / 'venv' / 'Scripts' / 'python.exe'
        if venv_py.exists():
            return str(venv_py)
    else:
        venv_py = BACKEND_DIR / 'venv' / 'bin' / 'python'
        if venv_py.exists():
            return str(venv_py)
    return sys.executable

def generate_test_plan(jmx_path: Path):
    """Generate parameterized JMX test plan from template."""
    if not TEMPLATE_JMX.exists():
        raise FileNotFoundError(f"Template JMX not found at {TEMPLATE_JMX}")

    with open(TEMPLATE_JMX, 'r', encoding='utf-8') as f:
        content = f.read()

    replacements = {
        '${TARGET_HOST}': TARGET_HOST,
        '${TARGET_PORT}': str(TARGET_PORT),
        '${TARGET_PATH}': TARGET_PATH,
        '${VIRTUAL_USERS}': str(VUSERS),
        '${RAMP_UP}': str(RAMP_UP),
        '${DURATION}': str(DURATION),
        '${PROTOCOL}': 'http',
        '${METHOD}': 'GET',
    }
    for key, val in replacements.items():
        content = content.replace(key, val)

    with open(jmx_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"[CI-PERF] Prepared JMeter Test Plan: {jmx_path}")

def run_performance_test():
    print("==================================================================")
    print(" Jenkins CI/CD Stage 4 & 5: Automated Performance Testing         ")
    print("==================================================================")
    print(f"Target URL:       http://{TARGET_HOST}:{TARGET_PORT}{TARGET_PATH}")
    print(f"Virtual Users:    {VUSERS} VUs")
    print(f"Ramp-Up Period:   {RAMP_UP}s")
    print(f"Test Duration:    {DURATION}s")
    print(f"SLA Thresholds:   Avg <= {MAX_AVG_LATENCY}ms | P95 <= {MAX_P95_LATENCY}ms | Error <= {MAX_ERROR_RATE}% | Min Throughput >= {MIN_THROUGHPUT} rps")
    print(f"Strict Mode:      {'ENABLED' if STRICT_MODE else 'DISABLED'}")
    print("------------------------------------------------------------------")

    # 1. Clean previous execution artifacts to prevent result contamination
    for p in (RESULT_JTL, LOG_FILE, SUMMARY_JSON, HTML_REPORT):
        if p.exists():
            try:
                p.unlink()
            except Exception as e:
                print(f"[WARN] Could not delete old artifact {p}: {e}")

    # 2. Locate JMeter executable
    jmeter_bin = find_jmeter()
    print(f"JMeter Executable: {jmeter_bin}")

    # 3. Generate test plan
    temp_jmx = REPORTS_DIR / 'ci_test_plan.jmx'
    generate_test_plan(temp_jmx)

    # 4. Construct JMeter CLI command
    cmd = [
        jmeter_bin,
        '-n',
        '-t', str(temp_jmx),
        '-l', str(RESULT_JTL),
        '-j', str(LOG_FILE),
        f"-Jtarget_host={TARGET_HOST}",
        f"-Jtarget_port={TARGET_PORT}",
        f"-Jtarget_path={TARGET_PATH}",
        f"-Jthreads={VUSERS}",
        f"-Jrampup={RAMP_UP}",
        f"-Jduration={DURATION}"
    ]

    env = os.environ.copy()
    temp_dir = tempfile.gettempdir()
    env['JVM_ARGS'] = f"-Djava.util.prefs.userRoot={temp_dir} -Djava.awt.headless=true {env.get('JVM_ARGS', '')}"

    print(f"Executing JMeter: {' '.join(cmd)}")
    proc = subprocess.run(cmd, env=env, text=True)

    if proc.returncode != 0:
        print(f"\n❌ [ERROR] JMeter execution failed with exit code: {proc.returncode}")
        if LOG_FILE.exists():
            print("--- JMeter Log ---")
            with open(LOG_FILE, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()
                for line in lines[-25:]:
                    sys.stdout.write(line)
        sys.exit(proc.returncode)

    if not RESULT_JTL.exists() or RESULT_JTL.stat().st_size == 0:
        print(f"\n❌ [ERROR] JMeter completed but JTL results file was not generated or is empty: {RESULT_JTL}")
        sys.exit(1)

    print(f"✅ JMeter load test completed. Generated JTL: {RESULT_JTL} ({RESULT_JTL.stat().st_size} bytes)")

    # 5. Hand off to Phase 3 evaluate_ci_performance management command
    python_bin = find_python()
    manage_py = BACKEND_DIR / 'manage.py'

    eval_cmd = [
        python_bin, str(manage_py), 'evaluate_ci_performance',
        '--jtl', str(RESULT_JTL),
        '--vusers', str(VUSERS),
        '--duration', str(DURATION),
        '--max-avg', str(MAX_AVG_LATENCY),
        '--max-p95', str(MAX_P95_LATENCY),
        '--max-error', str(MAX_ERROR_RATE),
        '--min-throughput', str(MIN_THROUGHPUT),
        '--out-dir', str(REPORTS_DIR)
    ]
    if STRICT_MODE:
        eval_cmd.append('--strict')

    print(f"\n[CI-PERF] Invoking Canonical Analysis Engine:\n{' '.join(eval_cmd)}")
    eval_proc = subprocess.run(eval_cmd, text=True)
    sys.exit(eval_proc.returncode)

if __name__ == '__main__':
    run_performance_test()

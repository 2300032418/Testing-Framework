"""
CI/CD Automated Performance Test Runner for Jenkins Pipeline
Executes controlled JMeter load test against authorized local/staging environment.
Produces raw .jtl telemetry, computes exact NIST Type-7 percentiles, and generates
HTML and JSON reports for Jenkins archiving.
"""
import os
import sys
import subprocess
import time
import csv
import json
import math
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = BASE_DIR / 'backend'
REPORTS_DIR = BASE_DIR / 'devops' / 'jenkins' / 'reports'
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

TEMPLATE_JMX = BACKEND_DIR / 'apps' / 'performance' / 'templates' / 'jmeter' / 'template.jmx'
RESULT_JTL = REPORTS_DIR / 'ci_test_result.jtl'
LOG_FILE = REPORTS_DIR / 'jmeter_ci.log'
SUMMARY_JSON = REPORTS_DIR / 'performance_summary.json'
HTML_REPORT = REPORTS_DIR / 'performance_report.html'

# Configuration from environment with safe defaults
TARGET_HOST = os.getenv('PERF_TARGET_HOST', 'localhost')
TARGET_PORT = os.getenv('PERF_TARGET_PORT', '8000')
TARGET_PATH = os.getenv('PERF_TARGET_PATH', '/api/sample-target/')
VUSERS = int(os.getenv('PERF_VUSERS', '10'))
RAMP_UP = int(os.getenv('PERF_RAMP_UP', '2'))
DURATION = int(os.getenv('PERF_DURATION', '10'))

def find_jmeter():
    """Locate JMeter binary across environment, local path, and system PATH."""
    env_jmeter = os.getenv('JMETER_BIN')
    if env_jmeter and Path(env_jmeter).exists():
        return env_jmeter
    
    import shutil
    # On POSIX/Linux (e.g. Jenkins container), prioritize system Linux jmeter
    if os.name != 'nt':
        sys_jmeter = shutil.which('jmeter')
        if sys_jmeter:
            return sys_jmeter
        local_sh = BASE_DIR / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter'
        if local_sh.exists():
            try:
                os.chmod(local_sh, 0o755)
            except Exception:
                pass
            return str(local_sh)

    # On Windows, check local jmeter.bat
    local_bat = BASE_DIR / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter.bat'
    if local_bat.exists():
        return str(local_bat)
    
    local_sh = BASE_DIR / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter'
    if local_sh.exists():
        return str(local_sh)
    
    sys_jmeter = shutil.which('jmeter') or shutil.which('jmeter.bat')
    if sys_jmeter:
        return sys_jmeter
    
    return 'jmeter'

def generate_test_plan(jmx_path: Path):
    """Generate JMX plan configured for target."""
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
    print(f"[CI-PERF] Generated JMeter Plan: {jmx_path}")

def calculate_percentile(sorted_data, p):
    """Hyndman-Fan Type 7 linear interpolation (NIST standard)."""
    n = len(sorted_data)
    if n == 0:
        return 0.0
    if n == 1:
        return float(sorted_data[0])
    rank = (n - 1) * (p / 100.0)
    floor_idx = int(math.floor(rank))
    ceil_idx = int(math.ceil(rank))
    weight = rank - floor_idx
    return round(float(sorted_data[floor_idx]) + weight * float(sorted_data[ceil_idx] - sorted_data[floor_idx]), 2)

def analyze_jtl(jtl_file: Path):
    """Parse JTL file and compute all 11 performance metrics."""
    if not jtl_file.exists() or jtl_file.stat().st_size == 0:
        raise FileNotFoundError(f"JTL result file not found or empty: {jtl_file}")
    
    latencies = []
    success_count = 0
    failure_count = 0
    timestamps = []
    
    with open(jtl_file, 'r', encoding='utf-8', errors='replace') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            raise ValueError("JTL file has no header")
        
        # Identify indices
        ts_idx = 0
        elapsed_idx = 1
        success_idx = 7
        for i, col in enumerate(header):
            col_lower = col.strip().lower()
            if col_lower == 'timestamp' or col_lower == 'timestamp':
                ts_idx = i
            elif col_lower in ('elapsed', 'elapsedtime', 'time'):
                elapsed_idx = i
            elif col_lower in ('success', 'issuccess'):
                success_idx = i
        
        for row in reader:
            if not row or len(row) <= max(elapsed_idx, success_idx):
                continue
            try:
                latency = float(row[elapsed_idx])
                is_success = row[success_idx].strip().lower() == 'true'
                ts = float(row[ts_idx])
                
                latencies.append(latency)
                timestamps.append(ts)
                if is_success:
                    success_count += 1
                else:
                    failure_count += 1
            except (ValueError, IndexError):
                continue
    
    total = len(latencies)
    if total == 0:
        raise ValueError("No valid sample records found in JTL file")
    
    sorted_latencies = sorted(latencies)
    avg_latency = round(sum(latencies) / total, 2)
    min_latency = round(sorted_latencies[0], 2)
    max_latency = round(sorted_latencies[-1], 2)
    p50 = calculate_percentile(sorted_latencies, 50)
    p90 = calculate_percentile(sorted_latencies, 90)
    p95 = calculate_percentile(sorted_latencies, 95)
    
    # Duration in seconds
    if len(timestamps) > 1 and max(timestamps) > min(timestamps):
        actual_duration = (max(timestamps) - min(timestamps)) / 1000.0
    else:
        actual_duration = float(DURATION)
    
    if actual_duration <= 0:
        actual_duration = 1.0
        
    throughput = round(total / actual_duration, 2)
    error_rate = round((failure_count / total) * 100.0, 2)
    
    metrics = {
        'total_requests': total,
        'successful_requests': success_count,
        'failed_requests': failure_count,
        'avg_response_time_ms': avg_latency,
        'min_response_time_ms': min_latency,
        'max_response_time_ms': max_latency,
        'p50_response_time_ms': p50,
        'p90_response_time_ms': p90,
        'p95_response_time_ms': p95,
        'throughput_rps': throughput,
        'error_rate_percent': error_rate,
        'test_duration_sec': round(actual_duration, 2),
        'target_url': f"http://{TARGET_HOST}:{TARGET_PORT}{TARGET_PATH}",
        'virtual_users': VUSERS,
        'execution_timestamp': time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime())
    }
    return metrics

def generate_html_report(metrics: dict, html_path: Path):
    """Generate self-contained HTML performance report for Jenkins."""
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Jenkins CI Performance Test Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 30px; background: #0f172a; color: #f8fafc; }}
        .header {{ border-bottom: 2px solid #334155; padding-bottom: 16px; margin-bottom: 24px; }}
        h1 {{ color: #38bdf8; margin: 0 0 8px 0; font-size: 24px; }}
        .meta {{ color: #94a3b8; font-size: 14px; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }}
        .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 16px; }}
        .card-label {{ font-size: 12px; text-transform: uppercase; color: #94a3b8; font-weight: 600; margin-bottom: 6px; }}
        .card-val {{ font-size: 22px; font-weight: 700; color: #f1f5f9; }}
        .val-good {{ color: #34d399; }}
        .val-bad {{ color: #f87171; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 16px; background: #1e293b; border-radius: 8px; overflow: hidden; }}
        th, td {{ padding: 12px 16px; text-align: left; border-bottom: 1px solid #334155; font-size: 14px; }}
        th {{ background: #0f172a; color: #94a3b8; text-transform: uppercase; font-size: 12px; }}
        .badge {{ padding: 4px 8px; border-radius: 4px; font-weight: 600; font-size: 12px; }}
        .badge-success {{ background: #065f46; color: #34d399; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>⚡ Jenkins CI Performance Benchmark Report</h1>
        <div class="meta">Target: <strong>{metrics['target_url']}</strong> | Virtual Users: <strong>{metrics['virtual_users']}</strong> | Duration: <strong>{metrics['test_duration_sec']}s</strong> | Date: <strong>{metrics['execution_timestamp']}</strong></div>
    </div>

    <div class="grid">
        <div class="card">
            <div class="card-label">Total Requests</div>
            <div class="card-val">{metrics['total_requests']:,}</div>
        </div>
        <div class="card">
            <div class="card-label">Avg Latency</div>
            <div class="card-val">{metrics['avg_response_time_ms']} ms</div>
        </div>
        <div class="card">
            <div class="card-label">P95 Latency</div>
            <div class="card-val">{metrics['p95_response_time_ms']} ms</div>
        </div>
        <div class="card">
            <div class="card-label">Throughput</div>
            <div class="card-val val-good">{metrics['throughput_rps']} req/s</div>
        </div>
        <div class="card">
            <div class="card-label">Error Rate</div>
            <div class="card-val {'val-good' if metrics['error_rate_percent'] == 0 else 'val-bad'}">{metrics['error_rate_percent']}%</div>
        </div>
    </div>

    <table>
        <thead>
            <tr>
                <th>Metric Name</th>
                <th>Measured Value</th>
                <th>Standard Reference</th>
            </tr>
        </thead>
        <tbody>
            <tr><td>Minimum Latency</td><td>{metrics['min_response_time_ms']} ms</td><td>Best-case connection time</td></tr>
            <tr><td>P50 (Median) Latency</td><td>{metrics['p50_response_time_ms']} ms</td><td>50% of requests faster than this</td></tr>
            <tr><td>P90 Latency</td><td>{metrics['p90_response_time_ms']} ms</td><td>90% of requests faster than this</td></tr>
            <tr><td>P95 Latency</td><td>{metrics['p95_response_time_ms']} ms</td><td>95% SLA boundary</td></tr>
            <tr><td>Maximum Latency</td><td>{metrics['max_response_time_ms']} ms</td><td>Worst-case connection time</td></tr>
            <tr><td>Successful Requests</td><td>{metrics['successful_requests']}</td><td>HTTP 200/OK status</td></tr>
            <tr><td>Failed Requests</td><td>{metrics['failed_requests']}</td><td>HTTP 4xx/5xx or timeout</td></tr>
        </tbody>
    </table>
</body>
</html>"""
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"[CI-PERF] Generated HTML Report: {html_path}")

def main():
    print("==================================================================")
    print(" Jenkins CI/CD Automated Performance Testing Pipeline Runner      ")
    print("==================================================================")
    print(f"Target URL:    http://{TARGET_HOST}:{TARGET_PORT}{TARGET_PATH}")
    print(f"Virtual Users: {VUSERS}")
    print(f"Duration:      {DURATION}s")
    
    # 1. Clean previous results
    for p in (RESULT_JTL, LOG_FILE, SUMMARY_JSON, HTML_REPORT):
        if p.exists():
            p.unlink()

    # 2. Locate JMeter
    jmeter_bin = find_jmeter()
    print(f"Using JMeter:  {jmeter_bin}")

    # 3. Create test plan
    temp_jmx = REPORTS_DIR / 'ci_test_plan.jmx'
    generate_test_plan(temp_jmx)

    # 4. Execute non-GUI JMeter subprocess
    cmd = [
        jmeter_bin,
        '-n',
        '-t', str(temp_jmx),
        '-l', str(RESULT_JTL),
        '-j', str(LOG_FILE)
    ]
    print(f"Executing:     {' '.join(cmd)}")
    
    start_time = time.time()
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    elapsed = time.time() - start_time
    print(f"Execution finished in {elapsed:.2f} seconds with exit code: {proc.returncode}")

    if proc.returncode != 0:
        print("[ERROR] JMeter execution failed!")
        print("STDOUT:\n", proc.stdout)
        print("STDERR:\n", proc.stderr)
        sys.exit(proc.returncode)

    # 5. Parse metrics
    metrics = analyze_jtl(RESULT_JTL)
    
    # 6. Save JSON summary
    with open(SUMMARY_JSON, 'w', encoding='utf-8') as f:
        json.dump(metrics, f, indent=2)
    print(f"[CI-PERF] Saved Metrics Summary: {SUMMARY_JSON}")

    # 7. Generate HTML report
    generate_html_report(metrics, HTML_REPORT)
    print("[CI-PERF] Performance Execution Completed Successfully.")

if __name__ == '__main__':
    main()

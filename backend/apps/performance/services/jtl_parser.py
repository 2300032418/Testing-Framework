import csv
import os
import math
import logging
from typing import Dict, Any, List
from collections import defaultdict

logger = logging.getLogger(__name__)

class JTLParser:
    """
    Performance telemetry engine for Apache JMeter JTL result files (CSV format).
    Calculates statistically rigorous metrics:
    - Total, Successful, and Failed request counts
    - Response times: Mean, Min, Max, P50, P90, P95, P99
    - Actual throughput based on true test execution time
    - Error rate percentage and error message classification
    - Time-series buckets for frontend Recharts visualization
    - Automated performance diagnostics and SLA threshold observations

    Percentile Calculation Methodology:
    Linear Interpolation between Order Statistics (NIST / Hyndman-Fan Type 7).
    This is the recognized standard used by NumPy, R, Excel, and Apache JMeter.
    Formula:
        k = (N - 1) * (percentile / 100.0)
        value = sample[floor(k)] + (k - floor(k)) * (sample[ceil(k)] - sample[floor(k)])
    """

    @classmethod
    def parse_jtl(cls, jtl_path: str, configured_duration: int = 10, target_thresholds: dict = None) -> Dict[str, Any]:
        """
        Parses a JTL file and returns a complete, real performance telemetry payload.
        Never fabricates metrics.
        """
        if not os.path.exists(jtl_path) or os.path.getsize(jtl_path) == 0:
            logger.warning(f"JTL file {jtl_path} does not exist or is empty.")
            return cls._empty_metrics(configured_duration, error_message="No JMeter samples recorded in results file.")

        latencies: List[int] = []
        timestamps: List[int] = []
        sample_records: List[dict] = []
        successful_count = 0
        failed_count = 0
        error_breakdown = defaultdict(int)

        try:
            with open(jtl_path, mode='r', encoding='utf-8', errors='replace') as f:
                reader = csv.reader(f)
                header = next(reader, None)
                if not header:
                    return cls._empty_metrics(configured_duration, error_message="JTL file contains no header.")

                # Normalize header names to lowercase
                header_map = {col.strip().lower(): idx for idx, col in enumerate(header)}
                
                elapsed_idx = header_map.get('elapsed')
                success_idx = header_map.get('success')
                ts_idx = header_map.get('timestamp')
                resp_code_idx = header_map.get('responsecode')
                fail_msg_idx = header_map.get('failuremessage')
                grp_threads_idx = header_map.get('grpthreads')

                if elapsed_idx is None or success_idx is None:
                    return cls._empty_metrics(
                        configured_duration,
                        error_message="JTL format unrecognized: missing elapsed or success column."
                    )

                for row in reader:
                    if not row or len(row) <= max(elapsed_idx, success_idx):
                        continue
                    
                    try:
                        elapsed_ms = int(row[elapsed_idx].strip())
                        latencies.append(elapsed_ms)
                    except ValueError:
                        continue

                    ts_val = None
                    if ts_idx is not None and ts_idx < len(row):
                        try:
                            ts_val = int(row[ts_idx].strip())
                            timestamps.append(ts_val)
                        except ValueError:
                            pass

                    # Parse success flag
                    success_val = row[success_idx].strip().lower()
                    is_success = success_val in ('true', '1')

                    if is_success:
                        successful_count += 1
                    else:
                        failed_count += 1
                        msg = ""
                        if fail_msg_idx is not None and fail_msg_idx < len(row):
                            msg = row[fail_msg_idx].strip()
                        code = row[resp_code_idx].strip() if resp_code_idx is not None and resp_code_idx < len(row) else ""
                        err_key = f"HTTP {code}" if code else "Error"
                        if msg:
                            err_key = f"{err_key} - {msg}"
                        error_breakdown[err_key] += 1

                    threads_count = 1
                    if grp_threads_idx is not None and grp_threads_idx < len(row):
                        try:
                            threads_count = int(row[grp_threads_idx].strip())
                        except ValueError:
                            pass

                    sample_records.append({
                        'timestamp': ts_val,
                        'elapsed': elapsed_ms,
                        'success': is_success,
                        'threads': threads_count,
                    })

        except Exception as e:
            logger.error(f"Error parsing JTL file {jtl_path}: {e}")
            return cls._empty_metrics(configured_duration, error_message=f"Parser error: {str(e)}")

        total_requests = len(latencies)
        if total_requests == 0:
            return cls._empty_metrics(configured_duration, error_message="Zero requests recorded in test run.")

        # 1. Actual execution duration calculation
        actual_duration = float(configured_duration)
        min_ts = min(timestamps) if timestamps else 0
        max_ts = max(timestamps) if timestamps else 0
        if len(timestamps) >= 2 and max_ts > min_ts:
            time_span_sec = (max_ts - min_ts) / 1000.0
            if time_span_sec > 0.05:
                actual_duration = round(time_span_sec, 2)

        # 2. Response Time Statistics
        latencies.sort()
        avg_latency = round(sum(latencies) / total_requests, 2)
        min_latency = round(float(latencies[0]), 2)
        max_latency = round(float(latencies[-1]), 2)

        p50 = cls._calculate_percentile(latencies, 50.0)
        p90 = cls._calculate_percentile(latencies, 90.0)
        p95 = cls._calculate_percentile(latencies, 95.0)
        p99 = cls._calculate_percentile(latencies, 99.0)

        # 3. Throughput & Error Rate
        throughput = round(total_requests / max(actual_duration, 0.001), 2)
        error_rate = round((failed_count / total_requests) * 100.0, 2)

        # 4. Generate Time Series Data for Recharts
        time_series = cls._build_time_series(sample_records, min_ts, max_ts, actual_duration)

        # 5. Generate Performance Observations and Diagnostics
        observations = cls._generate_observations(
            avg_latency=avg_latency,
            p50=p50,
            p90=p90,
            p95=p95,
            throughput=throughput,
            error_rate=error_rate,
            failed_count=failed_count,
            thresholds=target_thresholds or {},
            error_breakdown=dict(error_breakdown)
        )

        return {
            'total_requests': total_requests,
            'successful_requests': successful_count,
            'failed_requests': failed_count,
            'avg_response_time': avg_latency,
            'min_response_time': min_latency,
            'max_response_time': max_latency,
            'p50': p50,
            'p90': p90,
            'p95': p95,
            'p99': p99,
            'throughput': throughput,
            'error_rate': error_rate,
            'actual_duration': actual_duration,
            'time_series': time_series,
            'error_breakdown': dict(error_breakdown),
            'observations': observations,
            'percentile_method': 'Linear Interpolation Between Order Statistics (NIST / Type 7)',
            'has_data': True,
        }

    @staticmethod
    def _calculate_percentile(sorted_samples: List[int], percentile: float) -> float:
        """
        Computes percentile using linear interpolation between order statistics (Type 7).
        """
        if not sorted_samples:
            return 0.0
        N = len(sorted_samples)
        if N == 1:
            return float(sorted_samples[0])
        k = (N - 1) * (percentile / 100.0)
        f = int(k)
        c = min(f + 1, N - 1)
        d = k - f
        return round(sorted_samples[f] + d * (sorted_samples[c] - sorted_samples[f]), 2)

    @classmethod
    def _build_time_series(cls, samples: List[dict], min_ts: int, max_ts: int, duration_sec: float) -> List[dict]:
        """
        Aggregates sample records into sequential time buckets for frontend chart curves.
        """
        if not samples or not min_ts or not max_ts or max_ts <= min_ts:
            return []

        # Determine optimal bucket width: aim for 10-25 data points
        total_span_sec = max((max_ts - min_ts) / 1000.0, 1.0)
        if total_span_sec <= 15:
            bucket_width_sec = 1.0
        elif total_span_sec <= 60:
            bucket_width_sec = 2.0
        elif total_span_sec <= 300:
            bucket_width_sec = 5.0
        else:
            bucket_width_sec = 10.0

        num_buckets = int(math.ceil(total_span_sec / bucket_width_sec))
        buckets = [[] for _ in range(num_buckets + 1)]

        for s in samples:
            if s['timestamp'] is None:
                continue
            offset_sec = (s['timestamp'] - min_ts) / 1000.0
            b_idx = min(int(offset_sec // bucket_width_sec), num_buckets)
            buckets[b_idx].append(s)

        timeline = []
        for idx, bucket_samples in enumerate(buckets):
            if not bucket_samples and idx > 0 and idx == len(buckets) - 1:
                continue
            
            elapsed_sec = int(idx * bucket_width_sec)
            mins = elapsed_sec // 60
            secs = elapsed_sec % 60
            time_label = f"{mins:02d}:{secs:02d}"

            if not bucket_samples:
                timeline.append({
                    'time': time_label,
                    'elapsedSec': elapsed_sec,
                    'avgResponseTime': 0,
                    'p50': 0,
                    'p90': 0,
                    'p95': 0,
                    'throughput': 0,
                    'errorRate': 0,
                    'successfulRequests': 0,
                    'failedRequests': 0,
                    'activeUsers': 0,
                })
                continue

            b_latencies = sorted([s['elapsed'] for s in bucket_samples])
            b_total = len(bucket_samples)
            b_success = sum(1 for s in bucket_samples if s['success'])
            b_failed = b_total - b_success
            b_avg = round(sum(b_latencies) / b_total, 2)
            b_p50 = cls._calculate_percentile(b_latencies, 50.0)
            b_p90 = cls._calculate_percentile(b_latencies, 90.0)
            b_p95 = cls._calculate_percentile(b_latencies, 95.0)
            b_tput = round(b_total / bucket_width_sec, 2)
            b_err_rate = round((b_failed / b_total) * 100.0, 2)
            b_vus = max((s.get('threads', 1) for s in bucket_samples), default=1)

            timeline.append({
                'time': time_label,
                'elapsedSec': elapsed_sec,
                'avgResponseTime': b_avg,
                'p50': b_p50,
                'p90': b_p90,
                'p95': b_p95,
                'throughput': b_tput,
                'errorRate': b_err_rate,
                'successfulRequests': b_success,
                'failedRequests': b_failed,
                'activeUsers': b_vus,
            })

        return timeline

    @classmethod
    def _generate_observations(cls, avg_latency: float, p50: float, p90: float, p95: float,
                                throughput: float, error_rate: float, failed_count: int,
                                thresholds: dict, error_breakdown: dict) -> List[dict]:
        """
        Analyzes performance metrics against benchmarks and generates
        actionable diagnostic observations.
        """
        obs = []

        max_lat_threshold = thresholds.get('threshold_max_latency')
        err_threshold = thresholds.get('threshold_error_rate')

        # 1. Latency SLA Check
        if max_lat_threshold:
            if avg_latency <= max_lat_threshold:
                obs.append({
                    'category': 'Latency SLA',
                    'status': 'PASS',
                    'message': f"Average response time ({avg_latency} ms) satisfied SLA threshold (<= {max_lat_threshold} ms).",
                    'severity': 'success'
                })
            else:
                obs.append({
                    'category': 'Latency SLA',
                    'status': 'FAIL',
                    'message': f"Average response time ({avg_latency} ms) exceeded maximum SLA limit ({max_lat_threshold} ms).",
                    'severity': 'danger'
                })

        # 2. Error Rate SLA Check
        if err_threshold is not None:
            if error_rate <= err_threshold:
                obs.append({
                    'category': 'Error Rate SLA',
                    'status': 'PASS',
                    'message': f"Error rate ({error_rate}%) is within tolerance threshold (<= {err_threshold}%).",
                    'severity': 'success'
                })
            else:
                obs.append({
                    'category': 'Error Rate SLA',
                    'status': 'FAIL',
                    'message': f"Error rate ({error_rate}%) breached SLA tolerance limit ({err_threshold}%).",
                    'severity': 'danger'
                })

        # 3. Tail Latency Degression Analysis (P95 vs P50)
        if p50 > 0:
            tail_ratio = round(p95 / p50, 2)
            if tail_ratio > 3.0:
                obs.append({
                    'category': 'Tail Latency Degradation',
                    'status': 'WARN',
                    'message': f"High latency disparity detected: P95 tail latency ({p95} ms) is {tail_ratio}x higher than median P50 ({p50} ms), indicating resource contention or GC pauses.",
                    'severity': 'warning'
                })
            elif tail_ratio > 1.8:
                obs.append({
                    'category': 'Tail Latency',
                    'status': 'INFO',
                    'message': f"Moderate tail latency spread (P95/P50 ratio: {tail_ratio}x). Service performance remains acceptable under concurrency.",
                    'severity': 'info'
                })

        # 4. Error Breakdown Analysis
        if failed_count > 0 and error_breakdown:
            top_errors = sorted(error_breakdown.items(), key=lambda x: x[1], reverse=True)[:3]
            summary_str = ", ".join([f"{k} ({v} occurrences)" for k, v in top_errors])
            obs.append({
                'category': 'Error Diagnostics',
                'status': 'FAIL',
                'message': f"Captured {failed_count} failures: {summary_str}",
                'severity': 'danger'
            })

        # 5. Throughput Capacity
        if throughput > 0:
            obs.append({
                'category': 'Capacity Throughput',
                'status': 'INFO',
                'message': f"System sustained an average processing capacity of {throughput} transactions per second.",
                'severity': 'info'
            })

        return obs

    @staticmethod
    def _empty_metrics(duration: int, error_message: str = "") -> Dict[str, Any]:
        return {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'avg_response_time': 0.0,
            'min_response_time': 0.0,
            'max_response_time': 0.0,
            'p50': 0.0,
            'p90': 0.0,
            'p95': 0.0,
            'p99': 0.0,
            'throughput': 0.0,
            'error_rate': 100.0 if error_message else 0.0,
            'actual_duration': duration,
            'time_series': [],
            'error_breakdown': {},
            'observations': [{
                'category': 'Execution Error',
                'status': 'FAIL',
                'message': error_message or "Execution resulted in zero metrics.",
                'severity': 'danger'
            }] if error_message else [],
            'percentile_method': 'Linear Interpolation Between Order Statistics (NIST / Type 7)',
            'has_data': False,
        }

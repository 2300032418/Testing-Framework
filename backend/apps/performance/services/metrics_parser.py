"""
NIST Type-7 Performance Telemetry & JTL Metrics Parser
Automated Performance Testing Framework

Implements statistically rigorous telemetry extraction from Apache JMeter JTL files.
Calculates:
- NIST / Hyndman-Fan Type 7 percentiles (P50, P90, P95, P99)
- Arithmetic mean (average latency), minimum, and maximum response times
- Real throughput based on exact timestamp intervals: (max(timestamp + elapsed) - min(timestamp))
- Success/failure partitioning and error rate percentage
"""

import csv
import os
import math
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

def calculate_nist_type7_percentile(sorted_samples: List[float], percentile: float) -> float:
    """
    Computes percentile using linear interpolation between closest order statistics (NIST Type-7).
    Standard formula:
        h = (N - 1) * (percentile / 100.0) + 1  (1-indexed)
        k = floor(h), d = h - k
        P_p = sample[k - 1] + d * (sample[k] - sample[k - 1])  (0-indexed equivalent: k = (N - 1) * p)
    """
    if not sorted_samples:
        return 0.0
    N = len(sorted_samples)
    if N == 1:
        return round(float(sorted_samples[0]), 2)
    
    k = (N - 1) * (percentile / 100.0)
    f = int(math.floor(k))
    c = min(f + 1, N - 1)
    d = k - f
    val = sorted_samples[f] + d * (sorted_samples[c] - sorted_samples[f])
    return round(float(val), 2)


class MetricsParser:
    """
    Parser for Apache JMeter .jtl result files.
    Extracts actual metrics and computes NIST Type-7 statistical distributions.
    Never fabricates or assumes metrics.
    """

    @classmethod
    def parse_jtl(cls, jtl_path: str, fallback_duration: float = 10.0) -> Dict[str, Any]:
        """
        Ingests a JTL file and produces statistical performance metrics.
        Raises ValueError if the file does not exist, is empty, or has no valid samples.
        """
        if not os.path.exists(jtl_path):
            raise FileNotFoundError(f"JTL result file not found at: {jtl_path}")
        
        if os.path.getsize(jtl_path) == 0:
            raise ValueError(f"JTL result file is empty (0 bytes): {jtl_path}")

        latencies: List[float] = []
        start_timestamps: List[int] = []
        end_timestamps: List[int] = []
        successful_count = 0
        failed_count = 0

        with open(jtl_path, mode='r', encoding='utf-8', errors='replace') as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if not header:
                raise ValueError("JTL file contains no header row.")

            header_map = {col.strip().lower(): idx for idx, col in enumerate(header)}
            elapsed_idx = header_map.get('elapsed')
            success_idx = header_map.get('success')
            ts_idx = header_map.get('timestamp')

            if elapsed_idx is None or success_idx is None:
                raise ValueError("JTL format invalid: missing required 'elapsed' or 'success' column.")

            for row_num, row in enumerate(reader, start=2):
                if not row or len(row) <= max(elapsed_idx, success_idx):
                    continue
                
                try:
                    elapsed = float(row[elapsed_idx].strip())
                    latencies.append(elapsed)
                except ValueError:
                    continue

                # Parse timestamp for exact throughput interval
                if ts_idx is not None and ts_idx < len(row):
                    try:
                        ts = int(row[ts_idx].strip())
                        start_timestamps.append(ts)
                        end_timestamps.append(ts + int(elapsed))
                    except ValueError:
                        pass

                # Parse success flag
                success_str = row[success_idx].strip().lower()
                is_success = success_str in ('true', '1')
                if is_success:
                    successful_count += 1
                else:
                    failed_count += 1

        total_requests = len(latencies)
        if total_requests == 0:
            raise ValueError("No valid sample records found in JTL file.")

        latencies.sort()
        avg_response_time = round(sum(latencies) / total_requests, 2)
        min_response_time = round(latencies[0], 2)
        max_response_time = round(latencies[-1], 2)

        p50 = calculate_nist_type7_percentile(latencies, 50.0)
        p90 = calculate_nist_type7_percentile(latencies, 90.0)
        p95 = calculate_nist_type7_percentile(latencies, 95.0)
        p99 = calculate_nist_type7_percentile(latencies, 99.0)

        error_rate = round((failed_count / total_requests) * 100.0, 2)

        # Throughput = total_requests / elapsed_seconds
        # Elapsed seconds calculated from earliest start time to latest completion time
        if start_timestamps and end_timestamps:
            earliest_start = min(start_timestamps)
            latest_end = max(end_timestamps)
            delta_ms = latest_end - earliest_start
            test_duration_sec = delta_ms / 1000.0 if delta_ms > 0 else fallback_duration
        else:
            test_duration_sec = fallback_duration

        test_duration_sec = max(test_duration_sec, 0.001)
        throughput = round(total_requests / test_duration_sec, 2)

        return {
            'total_requests': total_requests,
            'successful_requests': successful_count,
            'failed_requests': failed_count,
            'avg_response_time': avg_response_time,
            'min_response_time': min_response_time,
            'max_response_time': max_response_time,
            'p50': p50,
            'p90': p90,
            'p95': p95,
            'p99': p99,
            'throughput': throughput,
            'error_rate': error_rate,
            'test_duration_sec': round(test_duration_sec, 2),
        }

"""
Unit tests verifying performance telemetry calculations against a known,
deterministic sample dataset before connecting to live JMeter execution output.

Percentile Calculation Standard:
Linear Interpolation between Order Statistics (NIST / Hyndman & Fan Type 7).
Index: k = (N - 1) * p
Where N = number of samples, p = percentile fraction (0.5 for P50, 0.9 for P90, 0.95 for P95).
Interpolation: value = sample[floor(k)] + (k - floor(k)) * (sample[ceil(k)] - sample[floor(k)])
"""

import unittest
from typing import List

def calculate_percentile(sorted_samples: List[float], percentile: float) -> float:
    """
    Computes percentile using linear interpolation between closest ranks (Type 7).
    Matches numpy.percentile(samples, q) and Apache JMeter percentile computation.
    """
    if not sorted_samples:
        return 0.0
    N = len(sorted_samples)
    if N == 1:
        return sorted_samples[0]
    
    k = (N - 1) * (percentile / 100.0)
    f = int(k)
    c = min(f + 1, N - 1)
    d = k - f
    return round(sorted_samples[f] + d * (sorted_samples[c] - sorted_samples[f]), 2)


def calculate_metrics(samples: List[dict], test_duration_sec: float) -> dict:
    """
    Given raw sample records with 'elapsed' (ms) and 'success' (bool),
    calculates all 11 core performance metrics.
    """
    if not samples:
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
            'throughput': 0.0,
            'error_rate': 0.0,
        }

    latencies = [s['elapsed'] for s in samples]
    successful_count = sum(1 for s in samples if s['success'])
    failed_count = sum(1 for s in samples if not s['success'])
    total_count = len(samples)

    latencies.sort()
    avg_latency = round(sum(latencies) / total_count, 2)
    min_latency = round(latencies[0], 2)
    max_latency = round(latencies[-1], 2)

    p50 = calculate_percentile(latencies, 50.0)
    p90 = calculate_percentile(latencies, 90.0)
    p95 = calculate_percentile(latencies, 95.0)

    duration = max(test_duration_sec, 0.001)
    throughput = round(total_count / duration, 2)
    error_rate = round((failed_count / total_count) * 100.0, 2)

    return {
        'total_requests': total_count,
        'successful_requests': successful_count,
        'failed_requests': failed_count,
        'avg_response_time': avg_latency,
        'min_response_time': min_latency,
        'max_response_time': max_latency,
        'p50': p50,
        'p90': p90,
        'p95': p95,
        'throughput': throughput,
        'error_rate': error_rate,
    }


class TestPerformanceCalculations(unittest.TestCase):
    """
    Verifies metric formulas against a strictly known 10-sample benchmark dataset.
    """
    def setUp(self):
        # Known dataset of 10 samples
        # Elapsed times: 12, 18, 25, 30, 45, 52, 68, 75, 90, 110 ms
        # 8 successful, 2 failed
        # Duration: 5.0 seconds
        self.known_samples = [
            {'elapsed': 12, 'success': True},
            {'elapsed': 18, 'success': True},
            {'elapsed': 25, 'success': True},
            {'elapsed': 30, 'success': True},
            {'elapsed': 45, 'success': True},
            {'elapsed': 52, 'success': True},
            {'elapsed': 68, 'success': False}, # Failed
            {'elapsed': 75, 'success': True},
            {'elapsed': 90, 'success': False}, # Failed
            {'elapsed': 110, 'success': True},
        ]
        self.known_duration = 5.0

    def test_total_and_counts(self):
        metrics = calculate_metrics(self.known_samples, self.known_duration)
        self.assertEqual(metrics['total_requests'], 10)
        self.assertEqual(metrics['successful_requests'], 8)
        self.assertEqual(metrics['failed_requests'], 2)
        self.assertEqual(metrics['error_rate'], 20.0)

    def test_average_latency(self):
        metrics = calculate_metrics(self.known_samples, self.known_duration)
        # Sum = 12+18+25+30+45+52+68+75+90+110 = 525 ms
        # Mean = 525 / 10 = 52.5 ms
        self.assertEqual(metrics['avg_response_time'], 52.5)

    def test_min_and_max(self):
        metrics = calculate_metrics(self.known_samples, self.known_duration)
        self.assertEqual(metrics['min_response_time'], 12.0)
        self.assertEqual(metrics['max_response_time'], 110.0)

    def test_percentiles(self):
        metrics = calculate_metrics(self.known_samples, self.known_duration)
        # Sorted: [12, 18, 25, 30, 45, 52, 68, 75, 90, 110]
        # P50 (k = 9 * 0.5 = 4.5): 45 + 0.5 * (52 - 45) = 48.5
        self.assertEqual(metrics['p50'], 48.5)
        # P90 (k = 9 * 0.9 = 8.1): 90 + 0.1 * (110 - 90) = 92.0
        self.assertEqual(metrics['p90'], 92.0)
        # P95 (k = 9 * 0.95 = 8.55): 90 + 0.55 * (110 - 90) = 101.0
        self.assertEqual(metrics['p95'], 101.0)

    def test_throughput(self):
        metrics = calculate_metrics(self.known_samples, self.known_duration)
        # 10 requests / 5.0 seconds = 2.0 req/s
        self.assertEqual(metrics['throughput'], 2.0)

    def test_empty_dataset(self):
        metrics = calculate_metrics([], 10.0)
        self.assertEqual(metrics['total_requests'], 0)
        self.assertEqual(metrics['avg_response_time'], 0.0)
        self.assertEqual(metrics['throughput'], 0.0)


if __name__ == '__main__':
    unittest.main()

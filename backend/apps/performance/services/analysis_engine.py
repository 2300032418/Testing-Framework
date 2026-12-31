"""
Canonical Intelligent Analysis Engine
Automated Performance Testing Framework

Implements deterministic, explainable diagnostic rules comparing actual metrics
against configurable SLA thresholds.

Diagnostic Rule Matrix:
- R-LAT-01 [CRITICAL]: P95 > 1.5 * threshold_p95
- R-LAT-03 [WARNING] : threshold_p95 < P95 <= 1.5 * threshold_p95
- R-LAT-02 [WARNING] : Avg Latency > threshold_avg (evaluated independently of P95)
- R-ERR-01 [CRITICAL]: Error Rate > threshold_error
- R-TP-01  [WARNING] : Throughput < threshold_min_throughput (and Error Rate <= threshold_error)
- R-OK-01  [HEALTHY] : All thresholds satisfied with no warnings or critical issues

Status Precedence:
CRITICAL > WARNING > HEALTHY
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == '':
        return None
    return round(float(val), 2)


def _fmt(val: float) -> str:
    rounded = round(float(val), 2)
    text = f"{rounded:.2f}".rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


@dataclass
class DiagnosticFinding:
    rule_id: str
    severity: str        # 'CRITICAL', 'WARNING', 'HEALTHY'
    category: str        # 'LATENCY', 'ERROR_RATE', 'THROUGHPUT', 'BASELINE'
    title: str
    metric_name: str
    measured_value: Optional[float]
    threshold_value: Optional[float]
    mathematical_condition: str
    rationale: str
    is_violation: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AnalysisEngine:
    """
    Canonical rule evaluation engine.
    Used identically by manual UI execution and Jenkins CI pipeline automation.
    """

    @classmethod
    def evaluate(cls, metrics: Dict[str, Any], thresholds: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluates metrics against configured thresholds.
        
        Args:
            metrics: dict with avg_response_time, p95, error_rate, throughput
            thresholds: dict with threshold_avg_latency, threshold_p95_latency,
                             threshold_error_rate, threshold_min_throughput
        
        Returns:
            dict containing overall_status, total_issues_detected, critical_issues_count,
            warning_issues_count, detected_issues_summary (list of dicts), and is_passed.
        """
        metrics = metrics or {}
        thresholds = thresholds or {}

        avg_latency = _to_float(metrics.get('avg_response_time'))
        p95 = _to_float(metrics.get('p95'))
        error_rate = _to_float(metrics.get('error_rate'))
        throughput = _to_float(metrics.get('throughput'))

        raw_th_avg = thresholds.get('threshold_avg_latency')
        raw_th_p95 = thresholds.get('threshold_p95_latency')
        raw_th_err = thresholds.get('threshold_error_rate')
        raw_th_tp = thresholds.get('threshold_min_throughput')

        th_avg = _to_float(raw_th_avg if raw_th_avg is not None else 500.0)
        th_p95 = _to_float(raw_th_p95 if raw_th_p95 is not None else 800.0)
        th_err = _to_float(raw_th_err if raw_th_err is not None else 1.0)
        th_tp = _to_float(raw_th_tp if raw_th_tp is not None else 1.0)

        p95_critical_bound = round(th_p95 * 1.5, 2) if th_p95 is not None else None
        findings: List[DiagnosticFinding] = []
        missing_metrics: List[str] = []

        if avg_latency is None:
            missing_metrics.append('avg_response_time')
        if p95 is None:
            missing_metrics.append('p95')
        if error_rate is None:
            missing_metrics.append('error_rate')
        if throughput is None:
            missing_metrics.append('throughput')

        # =====================================================================
        # 1. P95 Latency Evaluation (Mutually Exclusive Severities)
        # =====================================================================
        if p95 is not None and th_p95 is not None and p95_critical_bound is not None:
            if p95 > p95_critical_bound:
                # R-LAT-01: Severe P95 Latency Spike (CRITICAL)
                findings.append(DiagnosticFinding(
                    rule_id='R-LAT-01',
                    severity='CRITICAL',
                    category='LATENCY',
                    title='Severe Tail Latency Spike (P95 Breach > 1.5x)',
                    metric_name='p95',
                    measured_value=p95,
                    threshold_value=p95_critical_bound,
                    mathematical_condition=(
                        f"P95 ({_fmt(p95)} ms) > Critical Threshold "
                        f"({_fmt(p95_critical_bound)} ms = 1.5 * {_fmt(th_p95)} ms)"
                    ),
                    rationale=(
                        f"Measured 95th percentile latency of {_fmt(p95)} ms exceeded the critical P95 SLA threshold "
                        f"of {_fmt(p95_critical_bound)} ms (1.5x the configured {_fmt(th_p95)} ms warning threshold). "
                        f"This indicates acute tail-end response degradation affecting the slowest 5% of requests."
                    ),
                    is_violation=True
                ))
            elif p95 > th_p95:
                # R-LAT-03: Moderate P95 Latency Violation (WARNING)
                findings.append(DiagnosticFinding(
                    rule_id='R-LAT-03',
                    severity='WARNING',
                    category='LATENCY',
                    title='Moderate Tail Latency Violation (P95 Breach)',
                    metric_name='p95',
                    measured_value=p95,
                    threshold_value=th_p95,
                    mathematical_condition=(
                        f"{_fmt(th_p95)} ms < P95 ({_fmt(p95)} ms) <= {_fmt(p95_critical_bound)} ms "
                        f"(Critical = 1.5 * {_fmt(th_p95)} ms)"
                    ),
                    rationale=(
                        f"Measured 95th percentile latency of {_fmt(p95)} ms exceeded the configured P95 SLA warning threshold "
                        f"of {_fmt(th_p95)} ms, but remained within the critical limit of {_fmt(p95_critical_bound)} ms. "
                        f"Tail-end requests experienced moderate concurrency queuing."
                    ),
                    is_violation=True
                ))

        # =====================================================================
        # 2. Average Latency Evaluation (Evaluated Independently of P95)
        # =====================================================================
        if avg_latency is not None and th_avg is not None and avg_latency > th_avg:
            # R-LAT-02: High Average Latency (WARNING)
            findings.append(DiagnosticFinding(
                rule_id='R-LAT-02',
                severity='WARNING',
                category='LATENCY',
                title='High Average Response Latency',
                metric_name='avg_response_time',
                measured_value=avg_latency,
                threshold_value=th_avg,
                mathematical_condition=f"Avg Latency ({_fmt(avg_latency)} ms) > Threshold ({_fmt(th_avg)} ms)",
                rationale=(
                    f"Mean response latency of {_fmt(avg_latency)} ms breached the configured average SLA threshold "
                    f"of {_fmt(th_avg)} ms. Typical user transactions experienced elevated processing overhead."
                ),
                is_violation=True
            ))

        # =====================================================================
        # 3. Error Rate Evaluation
        # =====================================================================
        if error_rate is not None and th_err is not None and error_rate > th_err:
            # R-ERR-01: Elevated Error Rate (CRITICAL)
            findings.append(DiagnosticFinding(
                rule_id='R-ERR-01',
                severity='CRITICAL',
                category='ERROR_RATE',
                title='Elevated Transaction Error Rate',
                metric_name='error_rate',
                measured_value=error_rate,
                threshold_value=th_err,
                mathematical_condition=f"Error Rate ({_fmt(error_rate)}%) > Threshold ({_fmt(th_err)}%)",
                rationale=(
                    f"Observed error rate of {_fmt(error_rate)}% breached the maximum acceptable tolerance "
                    f"of {_fmt(th_err)}%. Transactions aborted with HTTP 4xx/5xx status codes or socket timeouts."
                ),
                is_violation=True
            ))

        # =====================================================================
        # 4. Throughput Evaluation
        # =====================================================================
        error_within_sla = (error_rate is None or th_err is None or error_rate <= th_err)
        if throughput is not None and th_tp is not None and error_within_sla and throughput < th_tp:
            # R-TP-01: Throughput Below Target (WARNING)
            findings.append(DiagnosticFinding(
                rule_id='R-TP-01',
                severity='WARNING',
                category='THROUGHPUT',
                title='Throughput Below Expected Target',
                metric_name='throughput',
                measured_value=throughput,
                threshold_value=th_tp,
                mathematical_condition=f"Throughput ({_fmt(throughput)} req/s) < Target ({_fmt(th_tp)} req/s)",
                rationale=(
                    f"Measured throughput of {_fmt(throughput)} req/s fell below the expected minimum of "
                    f"{_fmt(th_tp)} req/s while error rates remained within tolerance. The system processed fewer "
                    f"transactions per second than configured under load."
                ),
                is_violation=True
            ))

        # =====================================================================
        # 5. Missing Metrics Guard (Never treat missing metrics as 0 or HEALTHY)
        # =====================================================================
        if missing_metrics:
            findings.append(DiagnosticFinding(
                rule_id='R-DATA-01',
                severity='WARNING',
                category='BASELINE',
                title='Incomplete Telemetry Metrics',
                metric_name='missing_metrics',
                measured_value=None,
                threshold_value=None,
                mathematical_condition=f"Missing metric values: {', '.join(missing_metrics)}",
                rationale=(
                    f"One or more required telemetry metrics were unavailable ({', '.join(missing_metrics)}). "
                    f"Missing values are not treated as zero and could not be evaluated against SLA thresholds."
                ),
                is_violation=True
            ))

        # =====================================================================
        # 6. Healthy Evaluation (Only when zero issues triggered & all metrics present)
        # =====================================================================
        if not findings:
            findings.append(DiagnosticFinding(
                rule_id='R-OK-01',
                severity='HEALTHY',
                category='BASELINE',
                title='Healthy Performance SLA Compliance',
                metric_name='all_metrics',
                measured_value=None,
                threshold_value=None,
                mathematical_condition="All metrics within configured SLA tolerances",
                rationale=(
                    f"All performance metrics satisfied configured SLAs: Avg Latency ({_fmt(avg_latency)} ms <= {_fmt(th_avg)} ms), "
                    f"P95 ({_fmt(p95)} ms <= {_fmt(th_p95)} ms), Error Rate ({_fmt(error_rate)}% <= {_fmt(th_err)}%), "
                    f"and Throughput ({_fmt(throughput)} req/s >= {_fmt(th_tp)} req/s)."
                ),
                is_violation=False
            ))

        # =====================================================================
        # 7. Overall Status Precedence (CRITICAL > WARNING > HEALTHY)
        # =====================================================================
        critical_count = sum(1 for f in findings if f.severity == 'CRITICAL' and f.is_violation)
        warning_count = sum(1 for f in findings if f.severity == 'WARNING' and f.is_violation)
        total_issues = critical_count + warning_count

        if critical_count > 0:
            overall_status = 'CRITICAL'
            is_passed = False
        elif warning_count > 0:
            overall_status = 'WARNING'
            # Warnings indicate degradation unless core telemetry was completely absent
            is_passed = len(missing_metrics) < 4
        else:
            overall_status = 'HEALTHY'
            is_passed = True

        return {
            'overall_status': overall_status,
            'is_passed': is_passed,
            'total_issues_detected': total_issues,
            'critical_issues_count': critical_count,
            'warning_issues_count': warning_count,
            'detected_issues_summary': [f.to_dict() for f in findings],
            'evaluated_metrics': {
                'avg_response_time': avg_latency,
                'p95': p95,
                'error_rate': error_rate,
                'throughput': throughput,
            },
            'evaluated_thresholds': {
                'threshold_avg_latency': th_avg,
                'threshold_p95_latency': th_p95,
                'threshold_p95_critical': p95_critical_bound,
                'threshold_error_rate': th_err,
                'threshold_min_throughput': th_tp,
            }
        }

"""
Optimization Recommendation Engine
Automated Performance Testing Framework

Translates detected performance diagnostic findings into actionable, qualitative
engineering recommendations.

Adheres strictly to the following engineering constraints:
1. Distinguishes observed symptoms from candidate root-cause areas.
2. Does NOT claim an exact root cause based solely on external performance telemetry.
3. Treats expected impact qualitatively rather than promising unverified percentage improvements.
4. Provides structured, concrete engineering steps.
"""

from typing import Dict, Any, List
from dataclasses import dataclass, asdict

@dataclass
class RecommendationItem:
    category: str
    severity: str
    title: str
    rationale: str
    suggested_action: str
    expected_impact: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RecommendationEngine:
    """
    Translates diagnostic findings from AnalysisEngine into prioritized recommendations.
    """

    @classmethod
    def generate_recommendations(cls, analysis_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Generates qualitative recommendations from structured diagnostic findings.
        
        Args:
            analysis_result: dict output from AnalysisEngine.evaluate(...)
            
        Returns:
            list of dicts matching OptimizationRecommendation model schema.
        """
        findings = analysis_result.get('detected_issues_summary', [])
        recommendations: List[RecommendationItem] = []
        rule_ids = {f.get('rule_id') for f in findings}

        # ---------------------------------------------------------------------
        # R-LAT-01: Severe P95 Latency Breach (> 1.5x)
        # ---------------------------------------------------------------------
        if 'R-LAT-01' in rule_ids:
            finding = next(f for f in findings if f.get('rule_id') == 'R-LAT-01')
            recommendations.append(RecommendationItem(
                category='DATABASE',
                severity='HIGH',
                title='Investigate Potential Database Query Delays & Concurrency Contention',
                rationale=(
                    f"Observed Symptom: {finding.get('rationale')} "
                    f"Possible Investigation Areas: Slow database queries, missing indexes leading to table scans, "
                    f"or lock/thread contention under concurrent requests."
                ),
                suggested_action=(
                    "1. Review database slow query logs for queries exceeding expected execution budgets.\n"
                    "2. Run EXPLAIN on ORM queries filtering or joining on unindexed columns.\n"
                    "3. Check index coverage on foreign keys and sorting columns.\n"
                    "4. Inspect ORM select_related and prefetch_related usage to check for N+1 query patterns."
                ),
                expected_impact=(
                    "May help reduce query wait time and improve latency consistency for tail-end requests "
                    "if database access is a contributing bottleneck."
                )
            ))
            recommendations.append(RecommendationItem(
                category='SERVER_CONFIG',
                severity='HIGH',
                title='Investigate Worker Thread Concurrency & Connection Pool Saturation',
                rationale=(
                    f"Observed Symptom: {finding.get('rationale')} "
                    f"Possible Investigation Areas: Gunicorn / WSGI worker thread queue backlog "
                    f"or database connection pool saturation under burst traffic."
                ),
                suggested_action=(
                    "1. Review Gunicorn / WSGI worker process, thread limits, and request backlog settings.\n"
                    "2. Inspect database max_connections configuration and connection pool reuse.\n"
                    "3. Check that database connections are recycled cleanly under concurrent load."
                ),
                expected_impact=(
                    "May help reduce worker request queuing and improve tail-latency stability "
                    "if server concurrency limits are saturating."
                )
            ))

        # ---------------------------------------------------------------------
        # R-LAT-03: Moderate P95 Latency Violation
        # ---------------------------------------------------------------------
        if 'R-LAT-03' in rule_ids and 'R-LAT-01' not in rule_ids:
            finding = next(f for f in findings if f.get('rule_id') == 'R-LAT-03')
            recommendations.append(RecommendationItem(
                category='DATABASE',
                severity='MEDIUM',
                title='Review Query Execution Plans & Index Coverage Opportunities',
                rationale=(
                    f"Observed Symptom: {finding.get('rationale')} "
                    f"Possible Investigation Areas: Moderate query execution delays, sequential scans on growing tables, "
                    f"or unpaginated response payloads."
                ),
                suggested_action=(
                    "1. Inspect database queries executed by the target endpoint.\n"
                    "2. Evaluate composite indexes for frequently filtered field combinations.\n"
                    "3. Review pagination chunk sizes to check for oversized result sets."
                ),
                expected_impact=(
                    "May improve query efficiency and help keep P95 latency within SLA limits "
                    "if query execution time contributes to tail latency."
                )
            ))

        # ---------------------------------------------------------------------
        # R-LAT-02: High Average Latency
        # ---------------------------------------------------------------------
        if 'R-LAT-02' in rule_ids:
            finding = next(f for f in findings if f.get('rule_id') == 'R-LAT-02')
            recommendations.append(RecommendationItem(
                category='CACHING',
                severity='MEDIUM',
                title='Evaluate Caching & Serialization Cost for Read-Heavy Endpoints',
                rationale=(
                    f"Observed Symptom: {finding.get('rationale')} "
                    f"Possible Investigation Areas: Repetitive read queries, un-cached compute paths, "
                    f"or heavy JSON payload serialization across requests."
                ),
                suggested_action=(
                    "1. Assess whether frequently requested static or read-mostly data can use in-memory caching.\n"
                    "2. Check ORM serialization overhead and consider selective field serialization.\n"
                    "3. Profile endpoint handler execution time to isolate slow application logic."
                ),
                expected_impact=(
                    "May reduce repeated compute cycles and lower average response times "
                    "if endpoints process cacheable read-heavy workloads."
                )
            ))

        # ---------------------------------------------------------------------
        # R-ERR-01: Elevated Error Rate
        # ---------------------------------------------------------------------
        if 'R-ERR-01' in rule_ids:
            finding = next(f for f in findings if f.get('rule_id') == 'R-ERR-01')
            recommendations.append(RecommendationItem(
                category='SERVER_CONFIG',
                severity='HIGH',
                title='Audit Application Error Logs & Connection Timeout Settings',
                rationale=(
                    f"Observed Symptom: {finding.get('rationale')} "
                    f"Possible Investigation Areas: Unhandled application exceptions (HTTP 5xx), request timeouts, "
                    f"rate-limiting responses (HTTP 4xx), or connection pool exhaustion."
                ),
                suggested_action=(
                    "1. Inspect application server logs and JMeter failure messages for failing HTTP status codes.\n"
                    "2. Review reverse proxy timeout settings (e.g., Nginx proxy_read_timeout and proxy_connect_timeout).\n"
                    "3. Verify database connection pool capacity against configured worker concurrency."
                ),
                expected_impact=(
                    "May help reduce failed transactions and stabilize error rates once the source of HTTP/socket errors is identified."
                )
            ))

        # ---------------------------------------------------------------------
        # R-TP-01: Throughput Below Target
        # ---------------------------------------------------------------------
        if 'R-TP-01' in rule_ids:
            finding = next(f for f in findings if f.get('rule_id') == 'R-TP-01')
            recommendations.append(RecommendationItem(
                category='NETWORK',
                severity='MEDIUM',
                title='Investigate Connection Reuse, Response Size & Concurrency Capacity',
                rationale=(
                    f"Observed Symptom: {finding.get('rationale')} "
                    f"Possible Investigation Areas: TCP connection establishment overhead, large uncompressed responses, "
                    f"request processing delays, or socket backlog limits."
                ),
                suggested_action=(
                    "1. Check HTTP Keep-Alive configuration on reverse proxy and upstream services.\n"
                    "2. Evaluate Gzip or Brotli compression for large JSON response payloads.\n"
                    "3. Inspect worker concurrency and socket backlog parameters under sustained load."
                ),
                expected_impact=(
                    "May help improve request throughput if connection setup, payload size, or worker scheduling is limiting capacity."
                )
            ))

        # ---------------------------------------------------------------------
        # R-OK-01: Healthy SLA Compliance
        # ---------------------------------------------------------------------
        if 'R-OK-01' in rule_ids:
            finding = next(f for f in findings if f.get('rule_id') == 'R-OK-01')
            recommendations.append(RecommendationItem(
                category='BASELINE',
                severity='LOW',
                title='Record Execution as Stable Performance Benchmark Baseline',
                rationale=(
                    f"Observed Result: {finding.get('rationale')} "
                    f"All evaluated latency, error rate, and throughput metrics met configured SLA thresholds."
                ),
                suggested_action=(
                    "1. Tag this execution profile as the reference baseline for future CI/CD regression comparisons.\n"
                    "2. Maintain regular automated load tests in pipeline to catch regressions early."
                ),
                expected_impact=(
                    "Expected to maintain continuous operational performance and provide early regression warning."
                )
            ))

        return [r.to_dict() for r in recommendations]

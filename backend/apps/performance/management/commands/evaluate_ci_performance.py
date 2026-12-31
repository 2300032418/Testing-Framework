"""
Unified CI/CD Performance Evaluation & Quality Gate Management Command
Automated Performance Testing Framework

Command:
    python manage.py evaluate_ci_performance

Workflow:
1. Ingests and validates JMeter .jtl telemetry.
2. Parses NIST Type-7 percentiles, response times, throughput, and error rates.
3. Invokes canonical AnalysisEngine for deterministic rule evaluation.
4. Invokes canonical RecommendationEngine for qualitative optimization guidance.
5. Persists TestExecution (source=JENKINS_CI), PerformanceResult, PerformanceAnalysis,
   and OptimizationRecommendations in MySQL.
6. Generates JSON and standalone HTML performance reports in --out-dir.
7. Evaluates Quality Gate exit code:
   - CRITICAL: exit code 1
   - WARNING: exit code 0 by default (exit code 1 if --strict is enabled)
   - HEALTHY: exit code 0
"""

import os
import sys
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.contrib.auth.models import User

from apps.applications.models import Application
from apps.performance.models import (
    TestConfiguration,
    TestExecution,
)
from apps.performance.services.unified_execution_service import UnifiedExecutionService


class Command(BaseCommand):
    help = "Evaluates JMeter CI/CD performance test results against SLA quality gates and saves diagnostics to MySQL."

    def add_arguments(self, parser):
        parser.add_argument(
            '--jtl',
            type=str,
            required=True,
            help="Path to the JMeter JTL result file."
        )
        parser.add_argument(
            '--vusers',
            type=int,
            default=10,
            help="Number of virtual users (default: 10)."
        )
        parser.add_argument(
            '--duration',
            type=int,
            default=10,
            help="Test duration in seconds (default: 10)."
        )
        parser.add_argument(
            '--max-avg',
            type=float,
            default=500.0,
            help="Maximum acceptable average latency in ms (default: 500.0)."
        )
        parser.add_argument(
            '--max-p95',
            type=float,
            default=800.0,
            help="Maximum acceptable P95 latency in ms (default: 800.0)."
        )
        parser.add_argument(
            '--max-error',
            type=float,
            default=1.0,
            help="Maximum acceptable error percentage (default: 1.0)."
        )
        parser.add_argument(
            '--min-throughput',
            type=float,
            default=1.0,
            help="Minimum acceptable throughput in req/s (default: 1.0)."
        )
        parser.add_argument(
            '--out-dir',
            type=str,
            default='devops/jenkins/reports',
            help="Directory to output performance_summary.json and performance_report.html."
        )
        parser.add_argument(
            '--strict',
            action='store_true',
            default=False,
            help="Strict mode: treat WARNING status as a build failure (exit code 1)."
        )
        parser.add_argument(
            '--config-id',
            type=int,
            default=None,
            help="Optional TestConfiguration ID to link this CI execution to."
        )
        parser.add_argument(
            '--app-id',
            type=int,
            default=None,
            help="Optional Application ID to link this CI execution to."
        )

    def handle(self, *args, **options):
        jtl_path = options['jtl']
        vusers = options['vusers']
        duration = options['duration']
        max_avg = options['max_avg']
        max_p95 = options['max_p95']
        max_error = options['max_error']
        min_tp = options['min_throughput']
        out_dir = Path(options['out_dir'])
        strict_mode = options['strict']
        config_id = options.get('config_id')
        app_id = options.get('app_id')

        out_dir.mkdir(parents=True, exist_ok=True)
        summary_json_path = out_dir / 'performance_summary.json'
        report_html_path = out_dir / 'performance_report.html'

        self.stdout.write(self.style.MIGRATE_HEADING("=================================================================="))
        self.stdout.write(self.style.MIGRATE_HEADING(" Jenkins CI/CD Unified Performance Quality Gate Evaluation"))
        self.stdout.write(self.style.MIGRATE_HEADING("=================================================================="))
        self.stdout.write(f"Target JTL File: {jtl_path}")
        self.stdout.write(f"Virtual Users:   {vusers} VUs | Duration: {duration}s")
        self.stdout.write(f"SLA Thresholds:  Avg <= {max_avg}ms | P95 <= {max_p95}ms | Error <= {max_error}% | Min Throughput >= {min_tp} rps")
        self.stdout.write(f"Strict Mode:     {'ENABLED' if strict_mode else 'DISABLED'}")

        # 1. Resolve or Create TestConfiguration for CI run
        test_config = self._resolve_test_configuration(config_id, app_id, vusers, duration, max_avg, max_p95, max_error, min_tp)

        # 2. Initialize Execution Record with source='JENKINS_CI'
        execution = TestExecution.objects.create(
            test_configuration=test_config,
            status='RUNNING',
            execution_source='JENKINS_CI',
            started_at=timezone.now(),
            logs=f"CI/CD Automated Execution initiated from evaluate_ci_performance.\nJTL: {jtl_path}\n"
        )

        threshold_overrides = {
            'threshold_avg_latency': max_avg,
            'threshold_p95_latency': max_p95,
            'threshold_p95_critical': round(float(max_p95) * 1.5, 2),
            'threshold_error_rate': max_error,
            'threshold_min_throughput': min_tp,
        }

        # 3. Process JTL through Unified Execution Service
        result_payload = UnifiedExecutionService.process_jtl_results(
            execution=execution,
            jtl_path=jtl_path,
            threshold_overrides=threshold_overrides,
            fallback_duration=float(duration)
        )

        # 4. Handle Execution Failure (e.g. missing or empty JTL)
        if result_payload['status'] == 'FAILED':
            failure_err = result_payload['error']
            self.stderr.write(self.style.ERROR(f"❌ EXECUTION FAILED: {failure_err}"))
            
            # Write minimal JSON report for artifact archiving
            error_report = {
                'status': 'FAILED',
                'failure_reason': failure_err,
                'overall_status': 'CRITICAL',
                'is_passed': False,
                'jtl_path': jtl_path,
                'timestamp': timezone.now().isoformat()
            }
            with open(summary_json_path, 'w', encoding='utf-8') as f:
                json.dump(error_report, f, indent=2)

            self._generate_html_report(report_html_path, error_report, None, None, [])
            sys.exit(1)

        # 5. Extract Metrics and Analysis Findings
        metrics = result_payload['metrics']
        analysis = result_payload['analysis_data']
        recommendations = result_payload['recommendations']
        overall_status = analysis['overall_status']

        # 6. Write Formatted Output to Console
        self.stdout.write("\n--------------------------------------------------------------------------------")
        self.stdout.write(f"{'METRIC':<20} | {'MEASURED':<12} | {'THRESHOLD / SLA':<18} | {'STATUS'}")
        self.stdout.write("--------------------------------------------------------------------------------")

        avg_pass = metrics['avg_response_time'] <= max_avg
        p95_pass = metrics['p95'] <= max_p95
        err_pass = metrics['error_rate'] <= max_error
        tp_pass = metrics['throughput'] >= min_tp

        avg_str = f"{metrics['avg_response_time']:.1f} ms"
        p95_str = f"{metrics['p95']:.1f} ms"
        err_str = f"{metrics['error_rate']:.2f} %"
        tp_str = f"{metrics['throughput']:.1f} rps"
        th_avg_str = f"<= {max_avg:.1f} ms"
        th_p95_str = f"<= {max_p95:.1f} ms"
        th_err_str = f"<= {max_error:.2f} %"
        th_tp_str = f">= {min_tp:.1f} rps"

        self.stdout.write(f"{'Average Latency':<20} | {avg_str:<12} | {th_avg_str:<18} | {'[PASS]' if avg_pass else '[FAIL]'}")
        self.stdout.write(f"{'P95 Latency':<20} | {p95_str:<12} | {th_p95_str:<18} | {'[PASS]' if p95_pass else '[FAIL]'}")
        self.stdout.write(f"{'Error Rate':<20} | {err_str:<12} | {th_err_str:<18} | {'[PASS]' if err_pass else '[FAIL]'}")
        self.stdout.write(f"{'Throughput':<20} | {tp_str:<12} | {th_tp_str:<18} | {'[PASS]' if tp_pass else '[FAIL]'}")
        self.stdout.write("--------------------------------------------------------------------------------")

        self.stdout.write(f"\nOverall Diagnostic Status: [{overall_status}]")
        self.stdout.write(f"Detected Issues:           {analysis['total_issues_detected']} (Critical: {analysis['critical_issues_count']}, Warning: {analysis['warning_issues_count']})")
        self.stdout.write(f"Generated Recommendations: {len(recommendations)}")

        # 7. Generate JSON and Standalone HTML Reports
        summary_payload = {
            'execution_id': execution.id,
            'run_id': execution.run_id,
            'source': execution.execution_source,
            'overall_status': overall_status,
            'is_passed': analysis['is_passed'],
            'timestamp': timezone.now().isoformat(),
            'metrics': metrics,
            'thresholds': threshold_overrides,
            'diagnostic_findings': analysis['detected_issues_summary'],
            'optimization_recommendations': recommendations
        }
        with open(summary_json_path, 'w', encoding='utf-8') as f:
            json.dump(summary_payload, f, indent=2)

        self._generate_html_report(report_html_path, summary_payload, metrics, analysis, recommendations)
        self.stdout.write(f"Artifacts saved:\n  - {summary_json_path}\n  - {report_html_path}")

        # 8. Quality Gate Decision Logic
        if overall_status == 'CRITICAL':
            self.stderr.write(self.style.ERROR("\n❌ QUALITY GATE FAILED: Critical performance issues or SLA violations detected!"))
            sys.exit(1)
        elif overall_status == 'WARNING':
            if strict_mode:
                self.stderr.write(self.style.ERROR("\n❌ QUALITY GATE FAILED (Strict Mode): Warnings detected in performance benchmark!"))
                sys.exit(1)
            else:
                self.stdout.write(self.style.WARNING("\n⚠️ QUALITY GATE UNSTABLE: Moderate latency or throughput warnings detected (Passing build in non-strict mode)."))
                return
        else:
            self.stdout.write(self.style.SUCCESS("\n✅ QUALITY GATE PASSED: All performance benchmarks satisfied configured SLAs!"))
            return

    def _resolve_test_configuration(self, config_id, app_id, vusers, duration, max_avg, max_p95, max_error, min_tp):
        """Resolves an existing configuration or creates a default CI configuration."""
        if config_id:
            try:
                return TestConfiguration.objects.get(id=config_id)
            except TestConfiguration.DoesNotExist:
                self.stdout.write(self.style.WARNING(f"Config ID {config_id} not found. Using default CI configuration."))

        # Look for existing Application
        app = None
        if app_id:
            app = Application.objects.filter(id=app_id).first()
        if not app:
            app = Application.objects.first()

        if not app:
            # Create a system user and default application if database is brand new
            user, _ = User.objects.get_or_create(username='ci_system', defaults={'email': 'ci@devops.internal'})
            app = Application.objects.create(
                user=user,
                name='CI/CD Target Service',
                target_url='http://backend:8000/api/sample-target/',
                description='Automated Jenkins CI/CD benchmark target.'
            )

        # Get or create CI TestConfiguration
        config, created = TestConfiguration.objects.get_or_create(
            application=app,
            name='Jenkins Automated CI Benchmark',
            defaults={
                'test_type': 'Load',
                'virtual_users': vusers,
                'duration': duration,
                'ramp_up': max(1, duration // 5),
                'threshold_avg_latency': max_avg,
                'threshold_p95_latency': max_p95,
                'threshold_error_rate': max_error,
                'threshold_min_throughput': min_tp,
                'target_endpoint': '/api/sample-target/'
            }
        )
        return config

    def _generate_html_report(self, report_path, summary_payload, metrics, analysis, recommendations):
        """Generates a standalone, beautifully styled HTML diagnostic report."""
        overall_status = summary_payload.get('overall_status', 'UNKNOWN')
        status_color = "#10b981" if overall_status == 'HEALTHY' else "#f59e0b" if overall_status == 'WARNING' else "#ef4444"

        recom_rows = ""
        for r in recommendations:
            sev_badge = f'<span style="background:#ef4444;color:#fff;padding:2px 8px;border-radius:4px;font-size:12px;">{r["severity"]}</span>' if r['severity'] == 'HIGH' else f'<span style="background:#f59e0b;color:#fff;padding:2px 8px;border-radius:4px;font-size:12px;">{r["severity"]}</span>'
            recom_rows += f"""
            <tr style="border-bottom:1px solid #e2e8f0;">
                <td style="padding:12px;font-weight:600;">{sev_badge}<br><small style="color:#64748b;">{r['category']}</small></td>
                <td style="padding:12px;"><strong>{r['title']}</strong><br><p style="margin:4px 0;color:#334155;font-size:13px;">{r['rationale']}</p></td>
                <td style="padding:12px;font-size:13px;white-space:pre-line;color:#1e293b;">{r['suggested_action']}</td>
                <td style="padding:12px;font-size:13px;color:#0f766e;">{r['expected_impact']}</td>
            </tr>
            """

        findings_rows = ""
        if analysis and 'detected_issues_summary' in analysis:
            for f in analysis['detected_issues_summary']:
                badge_bg = "#ef4444" if f['severity'] == 'CRITICAL' else "#f59e0b" if f['severity'] == 'WARNING' else "#10b981"
                findings_rows += f"""
                <tr style="border-bottom:1px solid #e2e8f0;">
                    <td style="padding:10px;"><span style="background:{badge_bg};color:#fff;padding:2px 6px;border-radius:4px;font-size:11px;">{f['rule_id']} [{f['severity']}]</span></td>
                    <td style="padding:10px;font-weight:500;">{f['title']}</td>
                    <td style="padding:10px;font-family:monospace;font-size:12px;">{f['mathematical_condition']}</td>
                    <td style="padding:10px;font-size:13px;color:#475569;">{f['rationale']}</td>
                </tr>
                """

        def _fmt_metric(val, suffix):
            return f"{float(val):.1f}{suffix}" if val is not None else "N/A"

        def _fmt_pct(val):
            return f"{float(val):.2f}%" if val is not None else "N/A"

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>CI/CD Performance Benchmark Report - {summary_payload.get('run_id', 'CI Run')}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f8fafc; color: #1e293b; margin: 0; padding: 24px; }}
        .container {{ max-width: 1100px; margin: 0 auto; background: #fff; padding: 32px; border-radius: 8px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); }}
        .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #e2e8f0; padding-bottom: 16px; margin-bottom: 24px; }}
        .badge {{ padding: 6px 14px; border-radius: 6px; color: #fff; font-weight: bold; font-size: 14px; text-transform: uppercase; background: {status_color}; }}
        .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 28px; }}
        .card {{ background: #f1f5f9; padding: 16px; border-radius: 6px; text-align: center; }}
        .card .val {{ font-size: 24px; font-weight: bold; color: #0f172a; margin-top: 4px; }}
        .card .lbl {{ font-size: 12px; color: #64748b; text-transform: uppercase; }}
        table {{ width: 100%; border-collapse: collapse; text-align: left; margin-bottom: 28px; }}
        th {{ background: #f8fafc; padding: 12px; border-bottom: 2px solid #cbd5e1; font-size: 13px; color: #475569; }}
        h2 {{ color: #0f172a; margin-top: 24px; margin-bottom: 12px; font-size: 18px; border-left: 4px solid #3b82f6; padding-left: 8px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1 style="margin:0;font-size:24px;">Automated Performance Testing Framework</h1>
                <p style="margin:4px 0 0;color:#64748b;">Execution: {summary_payload.get('run_id', 'CI Run')} | Source: {summary_payload.get('source', 'JENKINS_CI')} | {summary_payload.get('timestamp')}</p>
            </div>
            <div class="badge">{overall_status}</div>
        </div>

        {"<div class='grid'>" + f'''
            <div class="card"><div class="lbl">Average Latency</div><div class="val">{_fmt_metric(metrics.get("avg_response_time"), " ms")}</div></div>
            <div class="card"><div class="lbl">P95 Latency (NIST-7)</div><div class="val">{_fmt_metric(metrics.get("p95"), " ms")}</div></div>
            <div class="card"><div class="lbl">Throughput</div><div class="val">{_fmt_metric(metrics.get("throughput"), " req/s")}</div></div>
            <div class="card"><div class="lbl">Error Rate</div><div class="val">{_fmt_pct(metrics.get("error_rate"))}</div></div>
        ''' + "</div>" if metrics else ""}

        <h2>Diagnostic Rule Evaluations</h2>
        <table>
            <thead><tr><th>Rule ID</th><th>Finding Title</th><th>Mathematical Trigger</th><th>Explanation</th></tr></thead>
            <tbody>{findings_rows if findings_rows else "<tr><td colspan='4' style='padding:12px;text-align:center;'>No diagnostic findings.</td></tr>"}</tbody>
        </table>

        <h2>Actionable Optimization Recommendations</h2>
        <table>
            <thead><tr><th>Severity / Category</th><th>Recommendation</th><th>Suggested Engineering Steps</th><th>Expected Impact</th></tr></thead>
            <tbody>{recom_rows if recom_rows else "<tr><td colspan='4' style='padding:12px;text-align:center;'>No optimization recommendations needed.</td></tr>"}</tbody>
        </table>
    </div>
</body>
</html>
"""
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

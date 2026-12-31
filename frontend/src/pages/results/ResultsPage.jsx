import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  BarChart2,
  Clock,
  Zap,
  AlertOctagon,
  CheckCircle,
  XCircle,
  TrendingUp,
  Activity,
  ArrowUpRight,
  ArrowDownRight,
  ShieldCheck,
  AlertTriangle,
  FileText,
  Lightbulb,
  Terminal,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
  ReferenceLine,
} from 'recharts';
import MetricCard from '../../components/common/MetricCard';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getExecutions, getExecutionDetail, extractApiError } from '../../services/api';

const tooltipStyle = {
  backgroundColor: 'var(--bg-card)',
  borderColor: 'var(--border-color)',
  color: 'var(--text-primary)',
  borderRadius: 8,
};

const hasMetric = (val) => val !== null && val !== undefined && val !== '' && !Number.isNaN(Number(val));

const formatMetric = (val, unit = '', useLocale = false) => {
  if (!hasMetric(val)) return 'N/A';
  const num = Number(val);
  return `${useLocale ? num.toLocaleString() : num}${unit}`;
};

const getFindingUnit = (metricName) => {
  if (metricName === 'error_rate') return '%';
  if (metricName === 'throughput') return ' req/s';
  if (metricName === 'avg_response_time' || metricName === 'p95') return ' ms';
  return '';
};

const ResultsPage = () => {
  const navigate = useNavigate();
  const { executionId } = useParams();

  const [executions, setExecutions] = useState([]);
  const [selectedExecId, setSelectedExecId] = useState(executionId || '');
  const [currentRun, setCurrentRun] = useState(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState(null);

  const loadExecutions = useCallback(async () => {
    setLoadingList(true);
    setError(null);
    try {
      const execRes = await getExecutions({ page: 1, page_size: 50 });
      const runs = Array.isArray(execRes.data) ? execRes.data : [];
      setExecutions(runs);

      if (executionId) {
        setSelectedExecId(String(executionId));
      } else if (runs.length > 0) {
        setSelectedExecId(String(runs[0].id));
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load execution records.'));
    } finally {
      setLoadingList(false);
    }
  }, [executionId]);

  useEffect(() => {
    loadExecutions();
  }, [loadExecutions]);

  useEffect(() => {
    if (!selectedExecId) {
      setCurrentRun(null);
      return;
    }

    const fetchDetail = async () => {
      setLoadingDetail(true);
      try {
        const res = await getExecutionDetail(selectedExecId);
        setCurrentRun(res.data);
      } catch (err) {
        setError(extractApiError(err, 'Failed to load execution details.'));
      } finally {
        setLoadingDetail(false);
      }
    };
    fetchDetail();
  }, [selectedExecId]);

  if (loadingList) {
    return <LoadingSpinner message="Loading execution telemetry..." />;
  }

  if (executions.length === 0 && !currentRun) {
    return (
      <EmptyState
        title="No performance results available"
        description="Execute a JMeter test configuration or run the Jenkins CI pipeline to generate benchmark results."
        actionText="Go to Test Execution"
        onAction={() => navigate('/execution')}
      />
    );
  }

  const res = currentRun?.result || null;
  const analysis = res?.analysis || null;
  const findings = Array.isArray(analysis?.detectedIssuesSummary) ? analysis.detectedIssuesSummary : [];
  const recommendations = Array.isArray(analysis?.recommendations) ? analysis.recommendations : [];
  const thresholds = currentRun?.thresholds || {};

  const thAvg = thresholds.thresholdAvgLatency ?? 500;
  const thP95 = thresholds.thresholdP95Latency ?? 800;
  const thP95Crit = thresholds.thresholdP95Critical ?? Math.round(thP95 * 1.5 * 100) / 100;
  const thErr = thresholds.thresholdErrorRate ?? 1.0;
  const thTp = thresholds.thresholdMinThroughput ?? 1.0;

  const overallStatus = analysis?.overallStatus || (currentRun?.status === 'FAILED' ? 'FAILED' : 'UNKNOWN');
  const isCriticalOrFailed = overallStatus === 'CRITICAL' || overallStatus === 'FAILED' || currentRun?.status === 'FAILED';
  const isWarning = overallStatus === 'WARNING';

  const findingByMetric = findings.reduce((acc, f) => {
    if (f?.metric_name) {
      acc[f.metric_name] = f;
    }
    return acc;
  }, {});

  const getRowSlaStatus = (val, metricName, fallbackFn) => {
    if (!hasMetric(val)) return 'N/A';
    if (findingByMetric[metricName]) return findingByMetric[metricName].severity;
    if (analysis) {
      if (metricName === 'throughput' && hasMetric(thTp) && Number(val) < Number(thTp)) {
        return 'WARNING';
      }
      return 'HEALTHY';
    }
    return fallbackFn();
  };

  const rawPercentileItems = res
    ? [
        { name: 'Min', value: res.minResponseTime, fill: '#10b981' },
        { name: 'P50', value: res.p50, fill: '#06b6d4' },
        { name: 'Avg', value: res.avgResponseTime, fill: '#3b82f6' },
        { name: 'P90', value: res.p90, fill: '#f59e0b' },
        { name: 'P95', value: res.p95, fill: '#f97316' },
        { name: 'P99', value: res.p99, fill: '#f43f5e' },
        { name: 'Max', value: res.maxResponseTime, fill: '#e11d48' },
      ]
    : [];
  const percentileChartData = rawPercentileItems.filter((item) => hasMetric(item.value));
  const missingLatencyNames = rawPercentileItems
    .filter((item) => !hasMetric(item.value))
    .map((item) => item.name);
  const maxMeasuredPercentile = percentileChartData.reduce(
    (mx, item) => Math.max(mx, Number(item.value)),
    0
  );

  const slaComparisonChartData = res
    ? [
        ...(hasMetric(res.avgResponseTime)
          ? [{ metric: 'Avg Latency (ms)', actual: Number(res.avgResponseTime), threshold: thAvg }]
          : []),
        ...(hasMetric(res.p95)
          ? [{ metric: 'P95 Latency (ms)', actual: Number(res.p95), threshold: thP95, criticalThreshold: thP95Crit }]
          : []),
      ]
    : [];

  const requestOutcomeData = res
    ? [
        ...(hasMetric(res.successfulRequests)
          ? [{ name: 'Successful (2xx/3xx)', count: Number(res.successfulRequests), fill: '#10b981' }]
          : []),
        ...(hasMetric(res.failedRequests)
          ? [{ name: 'Failed (4xx/5xx/Err)', count: Number(res.failedRequests), fill: '#f43f5e' }]
          : []),
      ]
    : [];

  const throughputErrorData =
    res && hasMetric(res.throughput)
      ? [
          { name: 'Measured Throughput (req/s)', value: Number(res.throughput), fill: Number(res.throughput) >= thTp ? '#10b981' : '#f59e0b' },
          { name: 'Min Throughput SLA (req/s)', value: thTp, fill: '#3b82f6' },
        ]
      : [];

  return (
    <div>
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <BarChart2 size={26} color="var(--accent-primary)" />
            Performance Results, Analysis & Recommendations
          </h1>
          <p className="page-subtitle">
            Backend-calculated NIST Type-7 statistics, rule-based SLA diagnostics, and qualitative engineering recommendations.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={() => navigate('/history')}>
            Execution History
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/reports')}>
            <FileText size={15} />
            Reports Archive
          </button>
        </div>
      </div>

      <AlertBanner type="danger" message={error} onDismiss={() => setError(null)} />

      {/* Execution Selector Toolbar */}
      <div
        className="card"
        style={{
          marginBottom: '1.75rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '1rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flex: 1, minWidth: 280 }}>
          <label style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--text-secondary)', whiteSpace: 'nowrap', textTransform: 'uppercase' }}>
            Selected Execution:
          </label>
          <select
            className="form-select"
            value={selectedExecId}
            onChange={(e) => {
              setSelectedExecId(e.target.value);
              navigate(`/results/${e.target.value}`, { replace: true });
            }}
            style={{ maxWidth: 540, fontFamily: 'var(--font-mono)', fontSize: '0.85rem' }}
          >
            {executions.map((exec) => (
              <option key={exec.id} value={exec.id}>
                {exec.runId || `exec-${exec.id}`} — {exec.testName} ({exec.appName}) [{exec.executionSource} | {exec.status}]
              </option>
            ))}
          </select>
        </div>

        {currentRun && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
            <span className={`badge ${currentRun.executionSource === 'JENKINS_CI' ? 'badge-info' : 'badge-neutral'}`}>
              {currentRun.executionSource}
            </span>
            <StatusBadge status={currentRun.status} />
            {analysis && <StatusBadge status={analysis.overallStatus} />}
          </div>
        )}
      </div>

      {loadingDetail || !currentRun ? (
        <LoadingSpinner message="Loading execution metrics and diagnostics..." />
      ) : currentRun.status === 'FAILED' || !res ? (
        /* Failed or Incomplete Execution — NO fake zeroed metrics */
        <div className="card" style={{ border: '1px solid rgba(244, 63, 94, 0.35)' }}>
          <div className="card-header">
            <h3 className="card-title" style={{ color: 'var(--status-danger)' }}>
              <XCircle size={20} />
              Execution {currentRun.runId} — {currentRun.status}
            </h3>
            <StatusBadge status={currentRun.status} />
          </div>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.92rem', marginBottom: '1rem' }}>
            {currentRun.failureReason || 'This execution did not produce a valid JTL dataset, so no PerformanceResult or PerformanceAnalysis records were created.'}
          </p>
          {currentRun.logs && (
            <pre
              style={{
                background: 'var(--bg-surface)',
                border: '1px solid var(--border-color)',
                borderRadius: 6,
                padding: '0.9rem',
                fontSize: '0.78rem',
                color: 'var(--text-secondary)',
                maxHeight: 280,
                overflowY: 'auto',
                whiteSpace: 'pre-wrap',
              }}
            >
              {currentRun.logs}
            </pre>
          )}
        </div>
      ) : (
        <>
          {/* Verdict Banner */}
          <div
            style={{
              padding: '1.15rem 1.35rem',
              borderRadius: 'var(--radius-md)',
              backgroundColor: isCriticalOrFailed
                ? 'var(--status-danger-bg)'
                : isWarning
                  ? 'var(--status-warning-bg)'
                  : 'var(--status-success-bg)',
              border: `1px solid ${
                isCriticalOrFailed
                  ? 'rgba(244, 63, 94, 0.35)'
                  : isWarning
                    ? 'rgba(245, 158, 11, 0.35)'
                    : 'rgba(16, 185, 129, 0.35)'
              }`,
              marginBottom: '2rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '0.75rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
              {isCriticalOrFailed ? (
                <XCircle size={26} color="var(--status-danger)" />
              ) : isWarning ? (
                <AlertTriangle size={26} color="var(--status-warning)" />
              ) : (
                <CheckCircle size={26} color="var(--status-success)" />
              )}
              <div>
                <div
                  style={{
                    fontWeight: 800,
                    fontSize: '1.05rem',
                    color: isCriticalOrFailed
                      ? 'var(--status-danger)'
                      : isWarning
                        ? 'var(--status-warning)'
                        : 'var(--status-success)',
                  }}
                >
                  Analysis Status: {overallStatus}
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                  Target: <strong>{currentRun.appName}</strong> ({currentRun.targetUrl} &bull; {currentRun.targetEndpoint || '/'}) &bull; {currentRun.virtualUsers} VUs &bull; {currentRun.duration}s
                </div>
              </div>
            </div>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', textAlign: 'right' }}>
              <div>Run: <code style={{ color: 'var(--text-primary)', fontWeight: 700 }}>{currentRun.runId}</code></div>
              <div style={{ fontSize: '0.75rem', marginTop: 2 }}>Percentiles: NIST Type-7 Linear Interpolation</div>
            </div>
          </div>

          {/* 12 Core Metrics Grid (including P99) */}
          <div style={{ marginBottom: '0.75rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Performance Metrics Summary
            </h3>
            <span className="badge badge-info">12 Persisted Metrics</span>
          </div>

          <div className="metric-grid" style={{ marginBottom: '2rem' }}>
            <MetricCard label="Total Requests" value={formatMetric(res.totalRequests, '', true)} subtext="Total transactions" icon={Activity} color="#3b82f6" />
            <MetricCard label="Successful Requests" value={formatMetric(res.successfulRequests, '', true)} subtext="HTTP 2xx / 3xx" icon={CheckCircle} color="#10b981" />
            <MetricCard
              label="Failed Requests"
              value={formatMetric(res.failedRequests, '', true)}
              subtext="Errors / timeouts"
              icon={XCircle}
              color={!hasMetric(res.failedRequests) ? '#94a3b8' : Number(res.failedRequests) > 0 ? '#f43f5e' : '#10b981'}
            />
            <MetricCard
              label="Error Rate"
              value={formatMetric(res.errorRate, '%')}
              subtext={`SLA: <= ${thErr}%`}
              icon={AlertOctagon}
              color={!hasMetric(res.errorRate) ? '#94a3b8' : Number(res.errorRate) > thErr ? '#f43f5e' : '#10b981'}
            />
            <MetricCard
              label="Throughput"
              value={formatMetric(res.throughput, ' req/s')}
              subtext={`SLA: >= ${thTp} req/s`}
              icon={Zap}
              color={!hasMetric(res.throughput) ? '#94a3b8' : Number(res.throughput) < thTp ? '#f59e0b' : '#10b981'}
            />
            <MetricCard
              label="Average Latency"
              value={formatMetric(res.avgResponseTime, ' ms')}
              subtext={`SLA: <= ${thAvg} ms`}
              icon={Clock}
              color={!hasMetric(res.avgResponseTime) ? '#94a3b8' : Number(res.avgResponseTime) > thAvg ? '#f59e0b' : '#06b6d4'}
            />
            <MetricCard label="Minimum Latency" value={formatMetric(res.minResponseTime, ' ms')} subtext="Fastest sample" icon={ArrowDownRight} color={hasMetric(res.minResponseTime) ? '#10b981' : '#94a3b8'} />
            <MetricCard label="Maximum Latency" value={formatMetric(res.maxResponseTime, ' ms')} subtext="Slowest sample" icon={ArrowUpRight} color={hasMetric(res.maxResponseTime) ? '#f43f5e' : '#94a3b8'} />
            <MetricCard label="P50 (Median)" value={formatMetric(res.p50, ' ms')} subtext="50th percentile" icon={Clock} color={hasMetric(res.p50) ? '#3b82f6' : '#94a3b8'} />
            <MetricCard label="P90 Latency" value={formatMetric(res.p90, ' ms')} subtext="90th percentile" icon={TrendingUp} color={hasMetric(res.p90) ? '#f59e0b' : '#94a3b8'} />
            <MetricCard
              label="P95 Latency"
              value={formatMetric(res.p95, ' ms')}
              subtext={`SLA: <= ${thP95} ms (Critical > ${thP95Crit} ms)`}
              icon={AlertOctagon}
              color={!hasMetric(res.p95) ? '#94a3b8' : Number(res.p95) > thP95Crit ? '#f43f5e' : Number(res.p95) > thP95 ? '#f59e0b' : '#06b6d4'}
            />
            <MetricCard label="P99 Latency" value={formatMetric(res.p99, ' ms')} subtext="99th percentile tail" icon={AlertOctagon} color={hasMetric(res.p99) ? '#8b5cf6' : '#94a3b8'} />
          </div>

          {/* Actual Values vs Configured SLA Thresholds Table */}
          <div className="card" style={{ marginBottom: '2rem' }}>
            <div className="card-header">
              <h3 className="card-title">
                <ShieldCheck size={18} color="var(--accent-primary)" />
                Measured Metrics vs Configured SLA Thresholds
              </h3>
            </div>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>SLA Metric</th>
                    <th>Measured Value</th>
                    <th>Configured SLA Threshold</th>
                    <th>Unit</th>
                    <th>Threshold Comparison</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td style={{ fontWeight: 600 }}>Average Latency</td>
                    <td className="mono">{formatMetric(res.avgResponseTime, ' ms')}</td>
                    <td className="mono">&le; {thAvg} ms</td>
                    <td>ms</td>
                    <td>
                      <StatusBadge
                        status={getRowSlaStatus(
                          res.avgResponseTime,
                          'avg_response_time',
                          () => (Number(res.avgResponseTime) <= thAvg ? 'HEALTHY' : 'WARNING')
                        )}
                      />
                    </td>
                  </tr>
                  <tr>
                    <td style={{ fontWeight: 600 }}>P95 Tail Latency</td>
                    <td className="mono">{formatMetric(res.p95, ' ms')}</td>
                    <td className="mono">&le; {thP95} ms (Critical &gt; {thP95Crit} ms)</td>
                    <td>ms</td>
                    <td>
                      <StatusBadge
                        status={getRowSlaStatus(
                          res.p95,
                          'p95',
                          () => (Number(res.p95) > thP95Crit ? 'CRITICAL' : Number(res.p95) > thP95 ? 'WARNING' : 'HEALTHY')
                        )}
                      />
                    </td>
                  </tr>
                  <tr>
                    <td style={{ fontWeight: 600 }}>Error Rate</td>
                    <td className="mono">{formatMetric(res.errorRate, '%')}</td>
                    <td className="mono">&le; {thErr}%</td>
                    <td>%</td>
                    <td>
                      <StatusBadge
                        status={getRowSlaStatus(
                          res.errorRate,
                          'error_rate',
                          () => (Number(res.errorRate) <= thErr ? 'HEALTHY' : 'CRITICAL')
                        )}
                      />
                    </td>
                  </tr>
                  <tr>
                    <td style={{ fontWeight: 600 }}>Throughput</td>
                    <td className="mono">{formatMetric(res.throughput, ' req/s')}</td>
                    <td className="mono">&ge; {thTp} req/s</td>
                    <td>req/s</td>
                    <td>
                      <StatusBadge
                        status={getRowSlaStatus(
                          res.throughput,
                          'throughput',
                          () => (Number(res.throughput) >= thTp ? 'HEALTHY' : 'WARNING')
                        )}
                      />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Section 8: Intelligent Performance Analysis (Strictly from Backend) */}
          <div className="card" style={{ marginBottom: '2rem' }}>
            <div className="card-header">
              <h3 className="card-title">
                <ShieldCheck size={18} color="var(--accent-primary)" />
                Intelligent Performance Analysis
              </h3>
              {analysis && (
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <StatusBadge status={analysis.overallStatus} />
                  <span className="badge badge-neutral">Total Issues: {analysis.totalIssuesDetected}</span>
                  <span className="badge badge-danger">Critical: {analysis.criticalIssuesCount}</span>
                  <span className="badge badge-warning">Warning: {analysis.warningIssuesCount}</span>
                </div>
              )}
            </div>

            {!analysis || findings.length === 0 ? (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No diagnostic analysis findings recorded for this execution.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                {findings.map((finding, idx) => {
                  const sev = (finding.severity || '').toUpperCase();
                  const borderCol =
                    sev === 'CRITICAL'
                      ? 'rgba(244, 63, 94, 0.35)'
                      : sev === 'WARNING'
                        ? 'rgba(245, 158, 11, 0.35)'
                        : 'rgba(16, 185, 129, 0.35)';
                  const bgCol =
                    sev === 'CRITICAL'
                      ? 'var(--status-danger-bg)'
                      : sev === 'WARNING'
                        ? 'var(--status-warning-bg)'
                        : 'var(--status-success-bg)';

                  return (
                    <div
                      key={`${finding.rule_id}-${idx}`}
                      style={{
                        padding: '1rem 1.15rem',
                        borderRadius: 8,
                        backgroundColor: bgCol,
                        border: `1px solid ${borderCol}`,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.45rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                          <code style={{ fontWeight: 800, fontSize: '0.85rem', padding: '0.15rem 0.45rem', background: 'rgba(0,0,0,0.2)', borderRadius: 4 }}>
                            {finding.rule_id}
                          </code>
                          <span style={{ fontWeight: 700, fontSize: '0.95rem' }}>{finding.title}</span>
                        </div>
                        <StatusBadge status={finding.severity} />
                      </div>

                      <div className="mono" style={{ fontSize: '0.8rem', color: 'var(--text-primary)', marginBottom: '0.4rem' }}>
                        {hasMetric(finding.measured_value) && hasMetric(finding.threshold_value) ? (
                          <>
                            Observed: <strong>{finding.measured_value}{getFindingUnit(finding.metric_name)}</strong> | Configured Threshold: <strong>{finding.threshold_value}{getFindingUnit(finding.metric_name)}</strong> | Condition: {finding.mathematical_condition}
                          </>
                        ) : (
                          <>Condition: {finding.mathematical_condition}</>
                        )}
                      </div>

                      <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                        {finding.rationale}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Section 9: Optimization Recommendations (Strictly from Backend) */}
          <div className="card" style={{ marginBottom: '2rem' }}>
            <div className="card-header">
              <h3 className="card-title">
                <Lightbulb size={18} color="#f59e0b" />
                Optimization Recommendations
              </h3>
              <span className="badge badge-info">{recommendations.length} Recommendations</span>
            </div>

            {recommendations.length === 0 ? (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No optimization recommendations generated for this execution.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {recommendations.map((rec) => {
                  const sevUpper = (rec.severity || '').toUpperCase();
                  const sevBadgeClass =
                    sevUpper === 'HIGH'
                      ? 'badge-danger'
                      : sevUpper === 'MEDIUM'
                        ? 'badge-warning'
                        : 'badge-success';

                  return (
                    <div
                      key={rec.id}
                      style={{
                        padding: '1.1rem 1.25rem',
                        borderRadius: 8,
                        backgroundColor: 'var(--bg-surface)',
                        border: '1px solid var(--border-color)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.6rem' }}>
                        <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--text-primary)' }}>
                          {rec.title}
                        </div>
                        <div style={{ display: 'flex', gap: '0.45rem' }}>
                          <span className="badge badge-info">{rec.category}</span>
                          <span className={`badge ${sevBadgeClass}`}>{rec.severity}</span>
                        </div>
                      </div>

                      <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: '0.6rem', lineHeight: 1.5 }}>
                        <strong style={{ color: 'var(--text-primary)' }}>Observed Symptom & Candidate Areas: </strong>
                        {rec.rationale}
                      </div>

                      <div style={{ fontSize: '0.84rem', color: 'var(--text-primary)', marginBottom: '0.6rem', whiteSpace: 'pre-line', background: 'var(--bg-tertiary)', padding: '0.75rem', borderRadius: 6 }}>
                        <strong>Suggested Engineering Actions:</strong>
                        <div style={{ marginTop: '0.25rem', color: 'var(--text-secondary)' }}>{rec.suggestedAction}</div>
                      </div>

                      <div style={{ fontSize: '0.83rem', color: 'var(--status-success)' }}>
                        <strong>Qualitative Expected Impact: </strong>
                        <span style={{ color: 'var(--text-secondary)' }}>{rec.expectedImpact}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Recharts Visualizations */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(440px, 1fr))', gap: '1.5rem', marginBottom: '2rem' }}>
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Latency Percentile Distribution (ms)</h3>
                <span className="badge badge-info">NIST Type-7</span>
              </div>
              {missingLatencyNames.length > 0 && (
                <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                  Missing metrics not plotted as zero: {missingLatencyNames.join(', ')}
                </div>
              )}
              <div style={{ width: '100%', height: 260 }}>
                {percentileChartData.length === 0 ? (
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                    Latency metrics unavailable for this execution.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={percentileChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                      <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} />
                      <YAxis stroke="var(--text-muted)" fontSize={11} unit=" ms" />
                      <Tooltip contentStyle={tooltipStyle} formatter={(val) => [`${val} ms`, 'Latency']} />
                      {hasMetric(thAvg) && maxMeasuredPercentile >= thAvg * 0.5 && (
                        <ReferenceLine
                          y={thAvg}
                          stroke="#3b82f6"
                          strokeDasharray="3 3"
                          label={{ value: `Avg SLA (${thAvg} ms)`, position: 'insideTopRight', fill: '#3b82f6', fontSize: 10 }}
                        />
                      )}
                      {hasMetric(thP95) && maxMeasuredPercentile >= thP95 * 0.5 && (
                        <ReferenceLine
                          y={thP95}
                          stroke="#f59e0b"
                          strokeDasharray="4 4"
                          label={{ value: `P95 Warn (${thP95} ms)`, position: 'insideTopRight', fill: '#f59e0b', fontSize: 10 }}
                        />
                      )}
                      {hasMetric(thP95Crit) && maxMeasuredPercentile >= thP95 * 0.8 && (
                        <ReferenceLine
                          y={thP95Crit}
                          stroke="#f43f5e"
                          strokeDasharray="4 4"
                          label={{ value: `P95 Crit (${thP95Crit} ms)`, position: 'insideTopRight', fill: '#f43f5e', fontSize: 10 }}
                        />
                      )}
                      <Bar dataKey="value" name="Latency (ms)" radius={[6, 6, 0, 0]}>
                        {percentileChartData.map((entry, idx) => (
                          <Cell key={`pct-${idx}`} fill={entry.fill} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Measured Latency vs SLA Thresholds</h3>
                <span className="badge badge-neutral">SLA Check</span>
              </div>
              {(!hasMetric(res.avgResponseTime) || !hasMetric(res.p95)) && (
                <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                  Missing latency metrics omitted rather than plotted as zero.
                </div>
              )}
              <div style={{ width: '100%', height: 260 }}>
                {slaComparisonChartData.length === 0 ? (
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                    Avg/P95 latency metrics unavailable for SLA comparison.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={slaComparisonChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                      <XAxis dataKey="metric" stroke="var(--text-muted)" fontSize={11} />
                      <YAxis stroke="var(--text-muted)" fontSize={11} unit=" ms" />
                      <Tooltip contentStyle={tooltipStyle} formatter={(val) => (hasMetric(val) ? `${val} ms` : 'N/A')} />
                      <Legend />
                      <ReferenceLine
                        y={thP95}
                        stroke="#f59e0b"
                        strokeDasharray="4 4"
                        ifOverflow="extendDomain"
                      />
                      <ReferenceLine
                        y={thP95Crit}
                        stroke="#f43f5e"
                        strokeDasharray="4 4"
                        ifOverflow="extendDomain"
                      />
                      <Bar dataKey="actual" name="Measured (ms)" fill="#06b6d4" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="threshold" name="Configured Warning SLA (ms)" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="criticalThreshold" name="P95 Critical SLA (ms)" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Throughput vs Minimum SLA (req/s)</h3>
                <span className="badge badge-info" style={{ whiteSpace: 'nowrap' }}>Min SLA: {thTp} req/s</span>
              </div>
              <div style={{ width: '100%', height: 250 }}>
                {throughputErrorData.length === 0 ? (
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                    Throughput metric unavailable for this execution.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={throughputErrorData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                      <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} />
                      <YAxis stroke="var(--text-muted)" fontSize={11} unit=" req/s" />
                      <Tooltip contentStyle={tooltipStyle} formatter={(val) => [`${val} req/s`, 'Rate']} />
                      <ReferenceLine
                        y={thTp}
                        stroke="#3b82f6"
                        strokeDasharray="4 4"
                        ifOverflow="extendDomain"
                      />
                      <Bar dataKey="value" name="Throughput (req/s)" radius={[6, 6, 0, 0]}>
                        {throughputErrorData.map((entry, idx) => (
                          <Cell key={`tp-${idx}`} fill={entry.fill} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Request Outcome Breakdown (Error Rate: {formatMetric(res.errorRate, '%')})</h3>
                <span className="badge badge-neutral" style={{ whiteSpace: 'nowrap' }}>SLA &le; {thErr}%</span>
              </div>
              <div style={{ width: '100%', height: 250 }}>
                {requestOutcomeData.length === 0 ? (
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                    Request outcome counts unavailable for this execution.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={requestOutcomeData} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                      <XAxis type="number" stroke="var(--text-muted)" fontSize={11} />
                      <YAxis dataKey="name" type="category" stroke="var(--text-muted)" fontSize={11} width={150} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Requests" radius={[0, 6, 6, 0]}>
                        {requestOutcomeData.map((entry, idx) => (
                          <Cell key={`req-${idx}`} fill={entry.fill} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </div>

          {/* Execution Logs */}
          {currentRun.logs && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">
                  <Terminal size={18} color="var(--accent-primary)" />
                  Execution Logs ({currentRun.runId})
                </h3>
              </div>
              <pre
                style={{
                  background: 'var(--bg-surface)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 6,
                  padding: '0.9rem',
                  fontSize: '0.78rem',
                  color: 'var(--text-secondary)',
                  maxHeight: 240,
                  overflowY: 'auto',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {currentRun.logs}
              </pre>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default ResultsPage;

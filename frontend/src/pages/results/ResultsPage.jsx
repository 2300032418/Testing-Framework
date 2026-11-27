import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BarChart2,
  Clock,
  Zap,
  AlertOctagon,
  CheckCircle,
  XCircle,
  TrendingUp,
  Download,
  Filter,
  Activity,
  Layers,
  ArrowUpRight,
  ArrowDownRight,
  ShieldCheck,
  AlertTriangle,
  History,
  FileText,
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
  PieChart,
  Pie,
} from 'recharts';
import MetricCard from '../../components/common/MetricCard';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import { getExecutions, getReports } from '../../services/api';

const ResultsPage = () => {
  const navigate = useNavigate();
  const [executions, setExecutions] = useState([]);
  const [reports, setReports] = useState([]);
  const [selectedExecId, setSelectedExecId] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAnalytics = async () => {
      setLoading(true);
      try {
        const [execRes, reportRes] = await Promise.all([
          getExecutions(),
          getReports(),
        ]);
        const runs = execRes.data || [];
        setExecutions(runs);
        setReports(reportRes.data || []);
        if (runs.length > 0) {
          setSelectedExecId(runs[0].id);
        }
      } catch (err) {
        console.error('Failed to load execution analytics:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchAnalytics();
  }, []);

  if (loading) {
    return <LoadingSpinner message="Calculating performance telemetry & order-statistic percentiles..." />;
  }

  if (executions.length === 0) {
    return (
      <EmptyState
        title="No performance results available"
        description="Execute an Apache JMeter test scenario to generate latency distributions and throughput telemetry."
        actionText="Go to Test Execution"
        onAction={() => navigate('/execution')}
      />
    );
  }

  const currentRun = executions.find((e) => e.id === Number(selectedExecId) || e.id === selectedExecId) || executions[0];
  const matchingReport = reports.find((r) => r.executionId === (currentRun?.runId || `exec-${currentRun?.id}`) || r.id === currentRun?.id);
  const repMetrics = matchingReport?.metrics || {};

  const res = currentRun?.result || {};
  const avgLatency = res.avgResponseTime !== undefined ? res.avgResponseTime : (repMetrics.avg_latency || currentRun?.avgResponseTime || 0);
  const minLatency = res.minResponseTime !== undefined ? res.minResponseTime : (repMetrics.min_latency || 0);
  const maxLatency = res.maxResponseTime !== undefined ? res.maxResponseTime : (repMetrics.max_latency || 0);
  const p50 = res.p50 !== undefined ? res.p50 : (repMetrics.p50 || 0);
  const p90 = res.p90 !== undefined ? res.p90 : (repMetrics.p90 || 0);
  const p95 = res.p95 !== undefined ? res.p95 : (repMetrics.p95 || 0);
  const throughput = res.throughput !== undefined ? res.throughput : (repMetrics.throughput || currentRun?.throughput || 0);
  const errorRate = res.errorRate !== undefined ? res.errorRate : (repMetrics.error_rate !== undefined ? repMetrics.error_rate : (currentRun?.errorRate || 0));
  const successfulRequests = res.successfulRequests !== undefined ? res.successfulRequests : (repMetrics.successful_requests || currentRun?.successfulRequests || 0);
  const failedRequests = res.failedRequests !== undefined ? res.failedRequests : (repMetrics.failed_requests || currentRun?.failedRequests || 0);
  const totalRequests = res.totalRequests !== undefined ? res.totalRequests : (repMetrics.total_requests || (successfulRequests + failedRequests));

  // Observations and Real Time Series
  const observations = repMetrics.observations || [];
  const timeSeriesData = repMetrics.time_series && repMetrics.time_series.length > 0
    ? repMetrics.time_series
    : [
        { time: '00:00', avgResponseTime: avgLatency, p50: p50, p90: p90, p95: p95, throughput: throughput, errorRate: errorRate, successfulRequests: successfulRequests, failedRequests: failedRequests },
      ];

  const isFailed = (currentRun?.status || '').toUpperCase() === 'FAILED' || res.isPassed === false;

  // Chart 4: Percentile Comparison Data
  const percentileComparisonData = [
    { name: 'P50 (Median)', latency: p50, fill: '#06b6d4' },
    { name: 'Avg Latency', latency: avgLatency, fill: '#3b82f6' },
    { name: 'P90', latency: p90, fill: '#f59e0b' },
    { name: 'P95 (Tail)', latency: p95, fill: '#f43f5e' },
  ];

  // Chart 5: Success vs Failed Breakdown
  const requestOutcomeData = [
    { name: 'Successful', count: successfulRequests, fill: '#10b981' },
    { name: 'Failed', count: failedRequests, fill: '#f43f5e' },
  ];

  // Chart 6: Historical Test Run Comparison
  const historicalData = executions
    .filter((e) => (e.result?.avgResponseTime || e.avgResponseTime || 0) > 0)
    .slice(-7)
    .map((e) => ({
      run: e.runId || `exec-${e.id}`,
      avgLatency: e.result?.avgResponseTime || e.avgResponseTime || 0,
      p95: e.result?.p95 || e.p95 || 0,
      throughput: e.result?.throughput || e.throughput || 0,
      status: e.status,
    }));

  return (
    <div>
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <span
              style={{
                width: 32,
                height: 32,
                borderRadius: 8,
                background: 'linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(59, 130, 246, 0.2) 100%)',
                color: 'var(--accent-primary)',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                border: '1px solid rgba(6, 182, 212, 0.3)',
              }}
            >
              <BarChart2 size={18} />
            </span>
            Performance Analysis & Benchmark Telemetry
          </h1>
          <p className="page-subtitle">
            Statistical response time percentiles, request volume throughput, error diagnostics, and historical comparisons.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={() => navigate('/reports')}>
            <FileText size={15} />
            View Reports Archive
          </button>
        </div>
      </div>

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
          <label style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-secondary)', whiteSpace: 'nowrap', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            Active Execution:
          </label>
          <select
            className="form-select"
            value={selectedExecId}
            onChange={(e) => setSelectedExecId(e.target.value)}
            style={{ maxWidth: 520, fontFamily: 'var(--font-mono)', fontSize: '0.86rem' }}
          >
            {executions.map((exec) => (
              <option key={exec.id} value={exec.id}>
                {exec.runId || `exec-${exec.id}`} — {exec.testName} ({exec.appName}) [{exec.status}]
              </option>
            ))}
          </select>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>SLA Status:</span>
          <StatusBadge status={currentRun.status} />
        </div>
      </div>

      {/* Outcome Verdict Banner */}
      <div
        style={{
          padding: '1.15rem 1.35rem',
          borderRadius: 'var(--radius-md)',
          backgroundColor: isFailed ? 'var(--status-danger-bg)' : 'var(--status-success-bg)',
          border: `1px solid ${isFailed ? 'rgba(244, 63, 94, 0.3)' : 'rgba(16, 185, 129, 0.3)'}`,
          marginBottom: '2rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '0.75rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          {isFailed ? (
            <XCircle size={26} color="var(--status-danger)" />
          ) : (
            <CheckCircle size={26} color="var(--status-success)" />
          )}
          <div>
            <div style={{ fontWeight: 800, color: isFailed ? 'var(--status-danger)' : 'var(--status-success)', fontSize: '1.05rem' }}>
              {isFailed ? 'Performance Benchmark Failed / SLA Breached' : 'Performance Benchmark Passed All SLAs'}
            </div>
            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
              {isFailed
                ? (currentRun.failureReason || 'Response latency or error rate breached configured thresholds.')
                : 'All response time percentiles and error rate thresholds satisfied defined SLA specifications.'}
            </div>
          </div>
        </div>
        <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', textAlign: 'right' }}>
          <div>Run: <code style={{ color: 'var(--text-primary)', fontWeight: 700 }}>{currentRun.runId || `exec-${currentRun.id}`}</code></div>
          <div style={{ fontSize: '0.75rem', marginTop: 2 }}>Method: Linear Interpolation (NIST Type 7)</div>
        </div>
      </div>

      {/* Measured vs Calculated Categorization Notice */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
        <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
          Performance Metrics Summary
        </h3>
        <div style={{ display: 'flex', gap: '0.5rem', fontSize: '0.75rem' }}>
          <span className="badge badge-info" style={{ fontWeight: 600 }}>Measured Samples</span>
          <span className="badge badge-neutral" style={{ fontWeight: 600 }}>Calculated Statistics</span>
        </div>
      </div>

      {/* 11 Core KPI Metrics Grid */}
      <div className="metric-grid" style={{ marginBottom: '2rem' }}>
        <MetricCard
          label="Total Requests"
          value={totalRequests ? totalRequests.toLocaleString() : '0'}
          subtext="Measured total transactions"
          icon={Activity}
          color="#3b82f6"
        />
        <MetricCard
          label="Successful Requests"
          value={successfulRequests ? successfulRequests.toLocaleString() : '0'}
          subtext="Measured HTTP 2xx/3xx"
          icon={CheckCircle}
          color="#10b981"
        />
        <MetricCard
          label="Failed Requests"
          value={failedRequests ? failedRequests.toLocaleString() : '0'}
          subtext="Measured socket / HTTP errors"
          icon={XCircle}
          color={failedRequests > 0 ? '#f43f5e' : '#10b981'}
        />
        <MetricCard
          label="Error Rate"
          value={`${errorRate}%`}
          subtext="Calculated error percentage"
          icon={AlertOctagon}
          color={errorRate > 1.0 ? '#f43f5e' : '#10b981'}
        />
        <MetricCard
          label="Throughput"
          value={`${throughput} req/s`}
          subtext="Calculated transaction velocity"
          icon={Zap}
          color="#10b981"
        />
        <MetricCard
          label="Avg Response Time"
          value={`${avgLatency} ms`}
          subtext="Calculated arithmetic mean"
          icon={Clock}
          color="#06b6d4"
        />
        <MetricCard
          label="Minimum Latency"
          value={`${minLatency} ms`}
          subtext="Measured fastest response"
          icon={ArrowDownRight}
          color="#10b981"
        />
        <MetricCard
          label="Maximum Latency"
          value={`${maxLatency} ms`}
          subtext="Measured slowest response"
          icon={ArrowUpRight}
          color="#f43f5e"
        />
        <MetricCard
          label="P50 (Median)"
          value={`${p50} ms`}
          subtext="50% of requests faster than"
          icon={Clock}
          color="#3b82f6"
        />
        <MetricCard
          label="P90 Percentile"
          value={`${p90} ms`}
          subtext="90% of requests faster than"
          icon={TrendingUp}
          color="#f59e0b"
        />
        <MetricCard
          label="P95 Tail Latency"
          value={`${p95} ms`}
          subtext="95% tail latency ceiling"
          icon={AlertOctagon}
          color="#f43f5e"
        />
      </div>

      {/* Observations & Automated Diagnostic Section */}
      {observations.length > 0 && (
        <div className="card" style={{ marginBottom: '2rem' }}>
          <div className="card-header">
            <h3 className="card-title">
              <ShieldCheck size={18} color="var(--accent-primary)" />
              Performance Observations & SLA Diagnostics
            </h3>
            <span className="badge badge-info">{observations.length} Diagnostic Rules Evaluated</span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.85rem', marginTop: '0.5rem' }}>
            {observations.map((obs, idx) => {
              const isPass = obs.status === 'PASS';
              const isWarn = obs.status === 'WARN';
              const bgColor = isPass ? 'var(--status-success-bg)' : isWarn ? 'var(--status-warning-bg)' : 'var(--status-danger-bg)';
              const borderColor = isPass ? 'rgba(16, 185, 129, 0.3)' : isWarn ? 'rgba(245, 158, 11, 0.3)' : 'rgba(244, 63, 94, 0.3)';
              const textColor = isPass ? 'var(--status-success)' : isWarn ? 'var(--status-warning)' : 'var(--status-danger)';

              return (
                <div
                  key={idx}
                  style={{
                    padding: '0.85rem 1rem',
                    borderRadius: 8,
                    backgroundColor: bgColor,
                    border: `1px solid ${borderColor}`,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <span style={{ fontSize: '0.82rem', fontWeight: 700, color: textColor }}>{obs.category}</span>
                    <span style={{ fontSize: '0.72rem', fontWeight: 800, padding: '0.15rem 0.45rem', borderRadius: 4, backgroundColor: 'rgba(0,0,0,0.15)', color: textColor }}>
                      {obs.status}
                    </span>
                  </div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', lineHeight: 1.45 }}>
                    {obs.message}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Charts Section: 6 Recharts Visualizations */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(460px, 1fr))', gap: '1.5rem', marginBottom: '2rem' }}>
        
        {/* Chart 1: Response Time Curves (Avg vs P95) */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <Clock size={18} color="var(--accent-primary)" />
              1. Response Time Progression (Avg vs P95)
            </h3>
            <span className="badge badge-info">Real Timeline</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Latency curves plotted across the execution duration.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timeSeriesData}>
                <defs>
                  <linearGradient id="cyanArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.0} />
                  </linearGradient>
                  <linearGradient id="redArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis dataKey="time" stroke="var(--text-muted)" fontSize={11} />
                <YAxis stroke="var(--text-muted)" fontSize={11} unit=" ms" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-card)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                    borderRadius: 8,
                  }}
                />
                <Legend />
                <Area type="monotone" dataKey="avgResponseTime" stroke="#06b6d4" strokeWidth={2} fillOpacity={1} fill="url(#cyanArea)" name="Avg Latency (ms)" />
                <Area type="monotone" dataKey="p95" stroke="#f43f5e" strokeWidth={2} fillOpacity={1} fill="url(#redArea)" name="P95 Tail Latency (ms)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 2: Throughput Chart */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <Zap size={18} color="#10b981" />
              2. Transaction Throughput (req/s)
            </h3>
            <span className="badge badge-info">Velocity</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Processed requests per second over the active test window.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timeSeriesData}>
                <defs>
                  <linearGradient id="greenArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis dataKey="time" stroke="var(--text-muted)" fontSize={11} />
                <YAxis stroke="#10b981" fontSize={11} unit=" req/s" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-card)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                    borderRadius: 8,
                  }}
                />
                <Legend />
                <Area type="monotone" dataKey="throughput" stroke="#10b981" strokeWidth={2} fillOpacity={1} fill="url(#greenArea)" name="Throughput (req/s)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 3: Error Rate Progression */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <AlertOctagon size={18} color={errorRate > 0 ? '#f43f5e' : '#10b981'} />
              3. Error Rate Timeline (%)
            </h3>
            <span className="badge badge-neutral">Diagnostics</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Percentage of failed transactions mapped across the duration.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeSeriesData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis dataKey="time" stroke="var(--text-muted)" fontSize={11} />
                <YAxis stroke="var(--text-muted)" fontSize={11} unit=" %" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-card)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                    borderRadius: 8,
                  }}
                />
                <Legend />
                <Line type="monotone" dataKey="errorRate" stroke="#f43f5e" strokeWidth={2.5} name="Error Rate (%)" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 4: P50 / P90 / P95 Percentile Comparison */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <TrendingUp size={18} color="#f59e0b" />
              4. Percentile Distribution Comparison
            </h3>
            <span className="badge badge-info">Type 7 Interpolation</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Side-by-side comparison of Median (P50), Average, P90, and P95 Tail.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={percentileComparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} />
                <YAxis stroke="var(--text-muted)" fontSize={11} unit=" ms" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-card)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                    borderRadius: 8,
                  }}
                />
                <Bar dataKey="latency" name="Latency (ms)" radius={[6, 6, 0, 0]}>
                  {percentileComparisonData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 5: Successful vs Failed Requests */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <CheckCircle size={18} color="#10b981" />
              5. Request Outcome Ratio (Success vs Fail)
            </h3>
            <span className="badge badge-neutral">HTTP Audit</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Measured volume ratio of successful HTTP responses against errors.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={requestOutcomeData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis type="number" stroke="var(--text-muted)" fontSize={11} />
                <YAxis dataKey="name" type="category" stroke="var(--text-muted)" fontSize={11} width={90} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-card)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                    borderRadius: 8,
                  }}
                />
                <Bar dataKey="count" name="Total Requests" radius={[0, 6, 6, 0]}>
                  {requestOutcomeData.map((entry, index) => (
                    <Cell key={`cell-outcome-${index}`} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 6: Historical Test Run Comparison */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <History size={18} color="#8b5cf6" />
              6. Historical Test Run Benchmarking
            </h3>
            <span className="badge badge-info">{historicalData.length} Runs Tracked</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Latency and throughput progression across recorded executions.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {historicalData.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No historical benchmarks recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={historicalData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="run" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} unit=" ms" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--bg-card)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                      borderRadius: 8,
                    }}
                  />
                  <Legend />
                  <Bar dataKey="avgLatency" name="Avg Latency (ms)" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="p95" name="P95 Tail (ms)" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

      </div>
    </div>
  );
};

export default ResultsPage;

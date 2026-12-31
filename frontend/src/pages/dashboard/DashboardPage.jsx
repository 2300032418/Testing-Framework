import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Layers,
  PlaySquare,
  CheckCircle2,
  XCircle,
  Clock,
  ArrowRight,
  TrendingUp,
  PlusCircle,
  Activity,
  Zap,
  AlertTriangle,
  ShieldCheck,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  BarChart,
  Bar,
  Cell,
} from 'recharts';
import MetricCard from '../../components/common/MetricCard';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getDashboardSummary, getExecutions, extractApiError } from '../../services/api';

const tooltipStyle = {
  backgroundColor: 'var(--bg-card)',
  borderColor: 'var(--border-color)',
  color: 'var(--text-primary)',
  borderRadius: 8,
  boxShadow: 'var(--shadow-md)',
};

const DashboardPage = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState(null);
  const [recentExecutions, setRecentExecutions] = useState([]);
  const [error, setError] = useState(null);

  const loadDashboardData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [summaryRes, execRes] = await Promise.all([
        getDashboardSummary(),
        getExecutions({ page: 1, page_size: 5 }),
      ]);
      setSummary(summaryRes.data || {});
      setRecentExecutions(Array.isArray(execRes.data) ? execRes.data : []);
    } catch (err) {
      setError(extractApiError(err, 'Unable to retrieve dashboard telemetry from backend.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboardData();
  }, [loadDashboardData]);

  if (loading) {
    return <LoadingSpinner message="Loading performance metrics from backend database..." />;
  }

  const totalApps = summary?.totalApplications ?? 0;
  const totalConfigs = summary?.totalConfigurations ?? 0;
  const totalExecutions = summary?.totalExecutions ?? 0;
  const successfulTests = summary?.completedExecutions ?? 0;
  const failedTests = summary?.failedExecutions ?? 0;
  const avgLatency = summary?.avgResponseTime ?? 0;
  const avgP95 = summary?.avgP95Latency ?? 0;
  const avgThroughput = summary?.avgThroughput ?? 0;
  const overallStatus = summary?.overallStatus || 'NO_DATA';

  const trends = Array.isArray(summary?.trends) ? summary.trends : [];
  const healthDist = summary?.healthDistribution || { HEALTHY: 0, WARNING: 0, CRITICAL: 0 };

  const distributionData = [
    { name: 'HEALTHY', count: healthDist.HEALTHY || 0, fill: '#10b981' },
    { name: 'WARNING', count: healthDist.WARNING || 0, fill: '#f59e0b' },
    { name: 'CRITICAL', count: healthDist.CRITICAL || 0, fill: '#f43f5e' },
  ];

  const totalAnalyzed = (healthDist.HEALTHY || 0) + (healthDist.WARNING || 0) + (healthDist.CRITICAL || 0);

  const overallColor =
    overallStatus === 'CRITICAL'
      ? '#f43f5e'
      : overallStatus === 'WARNING'
        ? '#f59e0b'
        : overallStatus === 'HEALTHY'
          ? '#10b981'
          : '#94a3b8';

  return (
    <div>
      {/* Page Header */}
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
              <Activity size={18} />
            </span>
            Performance Operations Dashboard
          </h1>
          <p className="page-subtitle">
            Live aggregated KPIs, SLA health distribution, and trend telemetry from {totalApps} registered application{totalApps === 1 ? '' : 's'} and {totalConfigs} test configuration{totalConfigs === 1 ? '' : 's'}.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={loadDashboardData}>
            <RefreshCw size={15} />
            Refresh
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/applications')}>
            <Layers size={15} />
            Applications ({totalApps})
          </button>
          <button className="btn btn-primary" onClick={() => navigate('/tests/create')}>
            <PlusCircle size={15} />
            New Test Configuration
          </button>
        </div>
      </div>

      <AlertBanner
        type="danger"
        message={error}
        onDismiss={() => setError(null)}
      />

      {/* KPI Metric Cards (All 7 required KPIs) */}
      <div className="metric-grid">
        <MetricCard
          label="Total Test Executions"
          value={totalExecutions}
          subtext="MANUAL_UI & JENKINS_CI runs"
          icon={PlaySquare}
          color="#8b5cf6"
        />
        <MetricCard
          label="Successful Executions"
          value={successfulTests}
          subtext={`${summary?.passRate ?? 0}% SLA pass rate`}
          icon={CheckCircle2}
          color="#10b981"
        />
        <MetricCard
          label="Failed Executions"
          value={failedTests}
          subtext="Execution or JTL failures"
          icon={XCircle}
          color="#f43f5e"
        />
        <MetricCard
          label="Avg Response Time"
          value={`${avgLatency} ms`}
          subtext="Mean across completed runs"
          icon={Clock}
          color="#06b6d4"
        />
        <MetricCard
          label="Average P95 Latency"
          value={`${avgP95} ms`}
          subtext="Mean 95th percentile (NIST-7)"
          icon={TrendingUp}
          color="#f59e0b"
        />
        <MetricCard
          label="Average Throughput"
          value={`${avgThroughput} req/s`}
          subtext="Mean request rate"
          icon={Zap}
          color="#3b82f6"
        />
        <MetricCard
          label="Overall Performance Status"
          value={overallStatus === 'NO_DATA' ? 'N/A' : overallStatus}
          subtext={
            overallStatus === 'CRITICAL'
              ? 'Critical SLA violations detected'
              : overallStatus === 'WARNING'
                ? 'Moderate SLA warnings detected'
                : overallStatus === 'HEALTHY'
                  ? 'Latest run satisfies all SLAs'
                  : 'No analyzed executions yet'
          }
          icon={overallStatus === 'CRITICAL' ? AlertTriangle : ShieldCheck}
          color={overallColor}
        />
      </div>

      {/* Telemetry Charts Section */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(460px, 1fr))', gap: '1.5rem', marginBottom: '2rem' }}>
        {/* Chart 1: Average & P95 Latency Trends */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <TrendingUp size={18} color="var(--accent-primary)" />
              Average & P95 Latency Trends
            </h3>
            <span className="badge badge-info">Last {trends.length} Runs</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Mean response latency and P95 tail latency (ms) across chronological test executions.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {trends.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No completed test executions recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                  <defs>
                    <linearGradient id="dashCyan" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.0} />
                    </linearGradient>
                    <linearGradient id="dashViolet" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="runId" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} unit=" ms" />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Area type="monotone" dataKey="avgResponseTime" stroke="#06b6d4" strokeWidth={2} fillOpacity={1} fill="url(#dashCyan)" name="Avg Latency (ms)" />
                  <Area type="monotone" dataKey="p95" stroke="#8b5cf6" strokeWidth={2} fillOpacity={1} fill="url(#dashViolet)" name="P95 Latency (ms)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Chart 2: Throughput Trends */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <Zap size={18} color="#10b981" />
              Throughput Trends (req/s)
            </h3>
            <span className="badge badge-info">Transaction Rate</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Requests per second sustained across recent completed runs.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {trends.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No throughput telemetry recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                  <defs>
                    <linearGradient id="dashGreen" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="runId" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} unit=" rps" />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Area type="monotone" dataKey="throughput" stroke="#10b981" strokeWidth={2} fillOpacity={1} fill="url(#dashGreen)" name="Throughput (req/s)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Chart 3: Error-Rate Trends */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <XCircle size={18} color="#f43f5e" />
              Error-Rate Trends (%)
            </h3>
            <span className="badge badge-neutral">Reliability</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Percentage of HTTP 4xx/5xx or failed transactions per test execution.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {trends.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No error-rate telemetry recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="runId" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} unit="%" />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Line type="monotone" dataKey="errorRate" stroke="#f43f5e" strokeWidth={2.5} name="Error Rate (%)" dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Chart 4: HEALTHY, WARNING, CRITICAL Distribution */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <ShieldCheck size={18} color="#10b981" />
              SLA Analysis Distribution
            </h3>
            <span className="badge badge-neutral">{totalAnalyzed} Analyzed</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Distribution of HEALTHY, WARNING, and CRITICAL verdicts from the backend analysis engine.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {totalAnalyzed === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No diagnostic analysis records available yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={distributionData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="count" name="Executions" radius={[6, 6, 0, 0]}>
                    {distributionData.map((entry, idx) => (
                      <Cell key={`dist-${idx}`} fill={entry.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Recent Test Executions Table */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">
            <PlaySquare size={18} color="var(--accent-primary)" />
            Recent Test Executions
          </h3>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/history')}>
            View Full History
            <ArrowRight size={14} />
          </button>
        </div>

        {recentExecutions.length === 0 ? (
          <EmptyState
            title="No test executions logged in database"
            description="Launch your first JMeter performance test from the execution hub."
            actionText="Go to Test Execution"
            onAction={() => navigate('/execution')}
          />
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Execution ID</th>
                  <th>Source</th>
                  <th>Test Scenario</th>
                  <th>Application</th>
                  <th>Avg Latency</th>
                  <th>P95 Latency</th>
                  <th>Error Rate</th>
                  <th>Status</th>
                  <th>Analysis</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {recentExecutions.map((exec) => {
                  const res = exec.result || {};
                  const overall = res.analysis?.overallStatus;

                  return (
                    <tr key={exec.id}>
                      <td>
                        <code style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                          {exec.runId || `exec-${exec.id}`}
                        </code>
                      </td>
                      <td>
                        <span className={`badge ${exec.executionSource === 'JENKINS_CI' ? 'badge-info' : 'badge-neutral'}`}>
                          {exec.executionSource || 'MANUAL_UI'}
                        </span>
                      </td>
                      <td style={{ fontWeight: 600 }}>{exec.testName}</td>
                      <td>{exec.appName}</td>
                      <td className="mono">{res.avgResponseTime !== undefined ? `${res.avgResponseTime} ms` : '-'}</td>
                      <td className="mono">{res.p95 !== undefined ? `${res.p95} ms` : '-'}</td>
                      <td className="mono">
                        {res.errorRate !== undefined ? `${res.errorRate}%` : '-'}
                      </td>
                      <td>
                        <StatusBadge status={exec.status} />
                      </td>
                      <td>
                        {overall ? <StatusBadge status={overall} /> : <span style={{ color: 'var(--text-muted)' }}>-</span>}
                      </td>
                      <td>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => navigate(`/results/${exec.id}`)}
                        >
                          Details
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default DashboardPage;

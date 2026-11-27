import React, { useState, useEffect } from 'react';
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
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  BarChart,
  Bar,
} from 'recharts';
import MetricCard from '../../components/common/MetricCard';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getApplications, getExecutions } from '../../services/api';

const DashboardPage = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [apps, setApps] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    const loadDashboardData = async () => {
      setLoading(true);
      setError(null);
      try {
        const [appRes, execRes] = await Promise.all([
          getApplications(),
          getExecutions(),
        ]);
        setApps(appRes.data || []);
        setExecutions(execRes.data || []);
      } catch (err) {
        console.error('Failed to load dashboard data:', err);
        setError(err.response?.data?.detail || 'Unable to retrieve dashboard metrics from backend.');
      } finally {
        setLoading(false);
      }
    };
    loadDashboardData();
  }, []);

  const totalApps = apps.length;
  const totalExecutions = executions.length;
  const successfulTests = executions.filter((e) => (e.status || '').toUpperCase() === 'COMPLETED').length;
  const failedTests = executions.filter((e) => (e.status || '').toUpperCase() === 'FAILED').length;

  const validLatencyRuns = executions.filter(
    (e) => (e.result?.avgResponseTime || e.avgResponseTime || 0) > 0
  );
  const avgLatency =
    validLatencyRuns.length > 0
      ? Math.round(
          validLatencyRuns.reduce(
            (acc, curr) => acc + (curr.result?.avgResponseTime || curr.avgResponseTime || 0),
            0
          ) / validLatencyRuns.length
        )
      : 0;

  // Real database telemetry points for Recharts
  const dynamicTelemetryTrend = executions
    .filter((e) => (e.result?.avgResponseTime || e.avgResponseTime || 0) > 0)
    .slice(-6)
    .map((exec) => ({
      timestamp: exec.runId || `Run #${exec.id}`,
      avgLatency: exec.result?.avgResponseTime || exec.avgResponseTime || 0,
      p95Latency: exec.result?.p95 || exec.p95 || 0,
      throughput: exec.result?.throughput || exec.throughput || 0,
    }));

  const testTypeDistribution = [
    {
      name: 'Completed Runs',
      count: successfulTests,
      fill: '#10b981',
    },
    {
      name: 'Failed SLA Runs',
      count: failedTests,
      fill: '#f43f5e',
    },
  ];

  if (loading) {
    return <LoadingSpinner message="Aggregating performance metrics from MySQL database..." />;
  }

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
            Live telemetry, application benchmarking status, and test execution history from backend database.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={() => navigate('/applications')}>
            <Layers size={15} />
            Applications ({totalApps})
          </button>
          <button className="btn btn-primary" onClick={() => navigate('/tests/create')}>
            <PlusCircle size={15} />
            New Test Scenario
          </button>
        </div>
      </div>

      <AlertBanner
        type="danger"
        message={error}
        onDismiss={() => setError(null)}
      />

      {/* KPI Metric Cards */}
      <div className="metric-grid">
        <MetricCard
          label="Registered Services"
          value={totalApps}
          subtext="Owned target microservices"
          icon={Layers}
          color="#06b6d4"
        />
        <MetricCard
          label="Total Test Runs"
          value={totalExecutions}
          subtext="Database execution records"
          icon={PlaySquare}
          color="#8b5cf6"
        />
        <MetricCard
          label="Successful Tests"
          value={successfulTests}
          subtext={`${totalExecutions ? Math.round((successfulTests / totalExecutions) * 100) : 0}% SLA compliance rate`}
          icon={CheckCircle2}
          color="#10b981"
        />
        <MetricCard
          label="Failed Tests"
          value={failedTests}
          subtext="SLA breaches or timeouts"
          icon={XCircle}
          color="#f43f5e"
        />
        <MetricCard
          label="Avg Response Time"
          value={`${avgLatency} ms`}
          subtext="Mean latency across test runs"
          icon={Clock}
          color="#f59e0b"
        />
      </div>

      {/* Telemetry Charts Section */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(460px, 1fr))', gap: '1.5rem', marginBottom: '2rem' }}>
        {/* Latency & Throughput Trend */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <TrendingUp size={18} color="var(--accent-primary)" />
              Latency Response Curves (Avg vs P95)
            </h3>
            <span className="badge badge-info">Real Database Runs</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Mean latency vs P95 tail latency across executed performance scenarios.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {dynamicTelemetryTrend.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No completed test telemetry recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={dynamicTelemetryTrend}>
                  <defs>
                    <linearGradient id="cyanGlow" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.0} />
                    </linearGradient>
                    <linearGradient id="violetGlow" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="timestamp" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} unit="ms" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--bg-card)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                      borderRadius: 8,
                      boxShadow: 'var(--shadow-md)',
                    }}
                  />
                  <Legend />
                  <Area type="monotone" dataKey="avgLatency" stroke="#06b6d4" strokeWidth={2} fillOpacity={1} fill="url(#cyanGlow)" name="Avg Latency (ms)" />
                  <Area type="monotone" dataKey="p95Latency" stroke="#8b5cf6" strokeWidth={2} fillOpacity={1} fill="url(#violetGlow)" name="P95 Tail Latency (ms)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Execution Breakdown by Test Outcome */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">
              <Zap size={18} color="#10b981" />
              SLA Compliance Breakdown
            </h3>
            <span className="badge badge-neutral">Database Audit</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Passed vs Failed executions stored in database.
          </p>
          <div style={{ width: '100%', height: 260 }}>
            {totalExecutions === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No execution audit records available.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={testTypeDistribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                  <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--bg-card)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                      borderRadius: 8,
                      boxShadow: 'var(--shadow-md)',
                    }}
                  />
                  <Bar dataKey="count" name="Total Runs" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Latest Test Executions Table */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">
            <PlaySquare size={18} color="var(--accent-primary)" />
            Recent Load Test Executions
          </h3>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/execution')}>
            View All History
            <ArrowRight size={14} />
          </button>
        </div>

        {executions.length === 0 ? (
          <EmptyState
            title="No test executions logged in database"
            description="Trigger your first JMeter performance scenario from the execution hub."
            actionText="Launch Test"
            onAction={() => navigate('/execution')}
          />
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Execution ID</th>
                  <th>Test Scenario</th>
                  <th>Target Application</th>
                  <th>Virtual Users</th>
                  <th>Avg Response Time</th>
                  <th>Error Rate</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {executions.slice(0, 5).map((exec) => {
                  const res = exec.result || {};
                  const avgMs = res.avgResponseTime || exec.avgResponseTime;
                  const errRate = res.errorRate !== undefined ? res.errorRate : exec.errorRate;

                  return (
                    <tr key={exec.id}>
                      <td>
                        <code style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                          {exec.runId || `exec-${exec.id}`}
                        </code>
                      </td>
                      <td style={{ fontWeight: 600 }}>{exec.testName}</td>
                      <td>{exec.appName}</td>
                      <td>
                        <span className="mono" style={{ fontWeight: 600 }}>{exec.virtualUsers}</span> VUs
                      </td>
                      <td>
                        <span className="mono" style={{ fontWeight: 600 }}>
                          {avgMs ? `${avgMs} ms` : '-'}
                        </span>
                      </td>
                      <td>
                        <span
                          className="mono"
                          style={{
                            color: errRate > 1.0 ? 'var(--status-danger)' : 'var(--status-success)',
                            fontWeight: 700,
                          }}
                        >
                          {errRate !== undefined ? `${errRate}%` : '-'}
                        </span>
                      </td>
                      <td>
                        <StatusBadge status={exec.status} />
                      </td>
                      <td>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => navigate('/results')}
                        >
                          Telemetry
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

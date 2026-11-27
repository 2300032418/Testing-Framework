import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  PlaySquare,
  Play,
  RotateCcw,
  CheckCircle2,
  XCircle,
  Clock,
  Users,
  Activity,
  Layers,
  BarChart2,
  AlertTriangle,
} from 'lucide-react';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getTestPlans, getExecutions, startTestExecution } from '../../services/api';

const TestExecutionPage = () => {
  const navigate = useNavigate();
  const [testPlans, setTestPlans] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [selectedTestId, setSelectedTestId] = useState('');
  const [loading, setLoading] = useState(true);
  const [alert, setAlert] = useState(null);

  // Active execution state
  const [activeRun, setActiveRun] = useState(null);
  const [progress, setProgress] = useState(0);
  const [liveTelemetry, setLiveTelemetry] = useState({
    latency: 0,
    throughput: 0,
    errors: 0,
    elapsed: 0,
  });

  const timerRef = useRef(null);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [plansRes, execsRes] = await Promise.all([
        getTestPlans(),
        getExecutions(),
      ]);
      const plans = plansRes.data || [];
      setTestPlans(plans);
      setExecutions(execsRes.data || []);
      if (plans.length > 0) {
        setSelectedTestId(plans[0].id);
      }
    } catch (err) {
      setAlert({ type: 'danger', message: 'Failed to retrieve test data.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const handleStartExecution = async () => {
    const plan = testPlans.find((p) => p.id === Number(selectedTestId) || p.id === selectedTestId);
    if (!plan) {
      setAlert({ type: 'warning', message: 'Please select a test scenario to execute.' });
      return;
    }

    setAlert({
      type: 'info',
      message: `Initiating test plan "${plan.name}" with ${plan.virtualUsers} Virtual Users...`,
    });

    try {
      const res = await startTestExecution({ testId: plan.id });
      const run = res.data;
      setActiveRun(run);
      setProgress(100);

      // Refresh real execution list from backend
      await fetchData();

      const isPassed = (run.status || '').toUpperCase() === 'COMPLETED';
      setAlert({
        type: isPassed ? 'success' : 'danger',
        message: isPassed
          ? `Execution ${run.runId || run.id} completed successfully in database! All SLA thresholds satisfied.`
          : `Execution ${run.runId || run.id} finished with failures. Performance SLA threshold exceeded: ${run.failureReason || ''}`,
      });
    } catch (err) {
      const msg = err.response?.data?.error || err.response?.data?.detail || 'Failed to start execution on backend.';
      setAlert({ type: 'danger', message: msg });
    }
  };

  const selectedPlanObj = testPlans.find((p) => p.id === Number(selectedTestId) || p.id === selectedTestId);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <PlaySquare size={26} color="var(--accent-primary)" />
            Load & Performance Test Execution Hub
          </h1>
          <p className="page-subtitle">
            Trigger non-GUI Apache JMeter execution runs, monitor active progress, and audit test history.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={() => navigate('/tests/create')}>
            Configure New Test
          </button>
        </div>
      </div>

      <AlertBanner
        type={alert?.type}
        message={alert?.message}
        onDismiss={() => setAlert(null)}
      />

      {/* Test Launch Controller Card */}
      <div className="card" style={{ marginBottom: '1.75rem' }}>
        <div className="card-header">
          <h3 className="card-title">
            <Play size={18} color="var(--accent-primary)" />
            Scenario Execution Controller
          </h3>
          <span className="badge badge-info">
            {testPlans.length} Test Scenarios Configured
          </span>
        </div>

        {testPlans.length === 0 ? (
          <EmptyState
            title="No test plans available"
            description="Create a performance test plan before launching execution."
            actionText="Create Test Plan"
            onAction={() => navigate('/tests/create')}
          />
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.25rem', alignItems: 'end' }}>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label">Select Performance Test Plan</label>
              <select
                className="form-select"
                value={selectedTestId}
                onChange={(e) => setSelectedTestId(e.target.value)}
                disabled={activeRun && activeRun.status === 'Running'}
              >
                {testPlans.map((plan) => (
                  <option key={plan.id} value={plan.id}>
                    {plan.name} — {plan.testType} ({plan.virtualUsers} VUs, {plan.appName})
                  </option>
                ))}
              </select>
            </div>

            {selectedPlanObj && (
              <div
                style={{
                  display: 'flex',
                  gap: '1rem',
                  fontSize: '0.85rem',
                  color: 'var(--text-secondary)',
                  padding: '0.65rem 0.85rem',
                  borderRadius: 6,
                  backgroundColor: 'var(--bg-tertiary)',
                }}
              >
                <div>
                  <Users size={14} style={{ display: 'inline', marginRight: 4 }} />
                  <strong>{selectedPlanObj.virtualUsers}</strong> VUs
                </div>
                <div>
                  <Clock size={14} style={{ display: 'inline', marginRight: 4 }} />
                  <strong>{selectedPlanObj.duration}s</strong> Duration
                </div>
                <div>
                  Type: <strong>{selectedPlanObj.testType}</strong>
                </div>
              </div>
            )}

            <div>
              <button
                className="btn btn-primary"
                onClick={handleStartExecution}
                disabled={activeRun && activeRun.status === 'Running'}
                style={{ width: '100%', padding: '0.7rem 1.25rem' }}
              >
                <Play size={16} />
                {activeRun && activeRun.status === 'Running' ? 'Test Run In Progress...' : 'Start Execution'}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Active Run Telemetry Panel */}
      {activeRun && (
        <div
          className="card"
          style={{
            marginBottom: '1.75rem',
            border: `1.5px solid ${activeRun.status === 'Running' ? 'var(--accent-primary)' : activeRun.status === 'Completed' ? 'var(--status-success)' : 'var(--status-danger)'}`,
          }}
        >
          <div className="card-header">
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  Active Execution: {activeRun.id}
                </span>
                <StatusBadge status={activeRun.status} />
              </div>
              <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                Scenario: <strong>{activeRun.testName}</strong> | Target: <strong>{activeRun.appName}</strong>
              </div>
            </div>

            {activeRun.status !== 'Running' && (
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => navigate('/results')}
              >
                <BarChart2 size={14} />
                View Full Results
              </button>
            )}
          </div>

          {/* Progress Bar */}
          <div style={{ margin: '1rem 0' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
              <span>Progress: {progress}%</span>
              <span>{activeRun.status === 'Running' ? `Running (${liveTelemetry.elapsed}s elapsed)` : activeRun.status}</span>
            </div>
            <div style={{ width: '100%', height: 10, backgroundColor: 'var(--bg-tertiary)', borderRadius: 6, overflow: 'hidden' }}>
              <div
                style={{
                  height: '100%',
                  width: `${progress}%`,
                  backgroundColor: activeRun.status === 'Failed' ? 'var(--status-danger)' : 'var(--accent-primary)',
                  transition: 'width 0.8s ease',
                }}
              />
            </div>
          </div>

          {/* Live Telemetry KPI Bar */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '1rem', marginTop: '1rem' }}>
            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Response Latency</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                {activeRun.status === 'Running' ? `${liveTelemetry.latency} ms` : `${activeRun.avgResponseTime} ms`}
              </div>
            </div>

            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Live Throughput</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--status-success)' }}>
                {activeRun.status === 'Running' ? `${liveTelemetry.throughput} req/s` : `${activeRun.throughput} req/s`}
              </div>
            </div>

            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Error Rate</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700, color: activeRun.errorRate > 1.0 ? 'var(--status-danger)' : 'var(--text-primary)' }}>
                {activeRun.status === 'Running' ? `${liveTelemetry.errors} errors` : `${activeRun.errorRate}%`}
              </div>
            </div>

            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Concurrency</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                {activeRun.virtualUsers} VUs
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Execution History Table */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">
            <Clock size={18} color="var(--accent-primary)" />
            Execution Audit History
          </h3>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Showing {executions.length} recorded runs
          </span>
        </div>

        {loading ? (
          <LoadingSpinner message="Loading historical test runs..." />
        ) : executions.length === 0 ? (
          <EmptyState
            title="No executions recorded"
            description="Run your first performance test above to populate test telemetry."
          />
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Test Plan Scenario</th>
                  <th>Target Application</th>
                  <th>Threads (VUs)</th>
                  <th>Avg Latency</th>
                  <th>P95 Latency</th>
                  <th>Throughput</th>
                  <th>Error Rate</th>
                  <th>Status</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {executions.map((exec) => (
                  <tr key={exec.id}>
                    <td>
                      <code style={{ fontSize: '0.8rem', fontWeight: 600 }}>{exec.runId || exec.id}</code>
                    </td>
                    <td style={{ fontWeight: 600 }}>{exec.testName}</td>
                    <td>{exec.appName}</td>
                    <td>{exec.virtualUsers} VUs</td>
                    <td>{(exec.result?.avgResponseTime || exec.avgResponseTime) ? `${exec.result?.avgResponseTime || exec.avgResponseTime} ms` : '-'}</td>
                    <td>{(exec.result?.p95 || exec.p95) ? `${exec.result?.p95 || exec.p95} ms` : '-'}</td>
                    <td>{(exec.result?.throughput || exec.throughput) ? `${exec.result?.throughput || exec.throughput} req/s` : '-'}</td>
                    <td>
                      <span
                        style={{
                          color: (exec.result?.errorRate ?? exec.errorRate) > 1.0 ? 'var(--status-danger)' : 'var(--status-success)',
                          fontWeight: 600,
                        }}
                      >
                        {(exec.result?.errorRate !== undefined ? exec.result.errorRate : exec.errorRate) !== undefined
                          ? `${exec.result?.errorRate ?? exec.errorRate}%`
                          : '-'}
                      </span>
                    </td>
                    <td>
                      <StatusBadge status={exec.status} />
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => navigate('/results')}
                      >
                        <BarChart2 size={13} />
                        Details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default TestExecutionPage;

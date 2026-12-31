import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  PlaySquare,
  Play,
  CheckCircle2,
  XCircle,
  Clock,
  Users,
  BarChart2,
  Layers,
  Sliders,
  RefreshCw,
  Terminal,
} from 'lucide-react';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import {
  getApplications,
  getTestPlans,
  getExecutions,
  getExecutionDetail,
  startTestExecution,
  extractApiError,
} from '../../services/api';

const TestExecutionPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialTestIdParam = searchParams.get('testId');

  const [apps, setApps] = useState([]);
  const [testPlans, setTestPlans] = useState([]);
  const [recentExecutions, setRecentExecutions] = useState([]);
  const [selectedAppId, setSelectedAppId] = useState('');
  const [selectedTestId, setSelectedTestId] = useState('');
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [alert, setAlert] = useState(null);

  // Active execution tracked via real backend polling
  const [activeRun, setActiveRun] = useState(null);
  const pollRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const fetchInitialData = useCallback(async () => {
    setLoading(true);
    try {
      const [appsRes, plansRes, execsRes] = await Promise.all([
        getApplications(),
        getTestPlans(),
        getExecutions({ page: 1, page_size: 8 }),
      ]);
      const loadedApps = Array.isArray(appsRes.data) ? appsRes.data : [];
      const loadedPlans = Array.isArray(plansRes.data) ? plansRes.data : [];
      const loadedExecs = Array.isArray(execsRes.data) ? execsRes.data : [];

      setApps(loadedApps);
      setTestPlans(loadedPlans);
      setRecentExecutions(loadedExecs);

      if (initialTestIdParam) {
        const matchedPlan = loadedPlans.find((p) => Number(p.id) === Number(initialTestIdParam));
        if (matchedPlan) {
          setSelectedAppId(String(matchedPlan.applicationId || ''));
          setSelectedTestId(String(matchedPlan.id));
          return;
        }
      }

      if (loadedApps.length > 0) {
        const firstAppId = String(loadedApps[0].id);
        setSelectedAppId(firstAppId);
        const firstAppPlan = loadedPlans.find((p) => Number(p.applicationId) === Number(firstAppId));
        if (firstAppPlan) {
          setSelectedTestId(String(firstAppPlan.id));
        } else if (loadedPlans.length > 0) {
          setSelectedTestId(String(loadedPlans[0].id));
          setSelectedAppId(String(loadedPlans[0].applicationId || ''));
        }
      }
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to load applications or test configurations.') });
    } finally {
      setLoading(false);
    }
  }, [initialTestIdParam]);

  useEffect(() => {
    fetchInitialData();
    return () => stopPolling();
  }, [fetchInitialData, stopPolling]);

  const handleAppChange = (appId) => {
    setSelectedAppId(appId);
    const matchingPlans = testPlans.filter((p) => Number(p.applicationId) === Number(appId));
    setSelectedTestId(matchingPlans.length > 0 ? String(matchingPlans[0].id) : '');
  };

  const pollExecutionStatus = useCallback((execId) => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const detailRes = await getExecutionDetail(execId);
        const updatedRun = detailRes.data;
        setActiveRun(updatedRun);

        const normStatus = (updatedRun.status || '').toUpperCase();
        if (normStatus === 'COMPLETED' || normStatus === 'FAILED' || normStatus === 'CANCELLED') {
          stopPolling();
          const execsRes = await getExecutions({ page: 1, page_size: 8 });
          setRecentExecutions(Array.isArray(execsRes.data) ? execsRes.data : []);

          if (normStatus === 'COMPLETED') {
            const analysisStatus = updatedRun.result?.analysis?.overallStatus || 'HEALTHY';
            setAlert({
              type: analysisStatus === 'CRITICAL' ? 'danger' : analysisStatus === 'WARNING' ? 'warning' : 'success',
              message: `Execution ${updatedRun.runId} finished (${analysisStatus}). Metrics and recommendations persisted in database.`,
            });
          } else {
            setAlert({
              type: 'danger',
              message: `Execution ${updatedRun.runId} ended with status ${normStatus}: ${updatedRun.failureReason || 'See logs for details.'}`,
            });
          }
        }
      } catch (err) {
        stopPolling();
        setAlert({
          type: 'danger',
          message: extractApiError(err, 'Lost connection while polling execution status.'),
        });
      }
    }, 2000);
  }, [stopPolling]);

  const handleStartExecution = async () => {
    const plan = testPlans.find((p) => Number(p.id) === Number(selectedTestId));
    if (!plan) {
      setAlert({ type: 'warning', message: 'Please select a valid test configuration before launching.' });
      return;
    }

    setStarting(true);
    setAlert({
      type: 'info',
      message: `Submitting JMeter execution request for "${plan.name}" (${plan.virtualUsers} VUs, ${plan.duration}s)...`,
    });

    try {
      const res = await startTestExecution({ testId: plan.id, asyncExecution: true });
      const run = res.data;
      setActiveRun(run);

      const normStatus = (run.status || '').toUpperCase();
      if (normStatus === 'PENDING' || normStatus === 'RUNNING') {
        setAlert({
          type: 'info',
          message: `Execution ${run.runId || `exec-${run.id}`} is ${normStatus}. Polling backend every 2 seconds for completion...`,
        });
        pollExecutionStatus(run.id);
      } else {
        const execsRes = await getExecutions({ page: 1, page_size: 8 });
        setRecentExecutions(Array.isArray(execsRes.data) ? execsRes.data : []);
      }
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to initiate performance test execution.') });
    } finally {
      setStarting(false);
    }
  };

  const handleManualRefresh = async () => {
    if (!activeRun?.id) return;
    try {
      const res = await getExecutionDetail(activeRun.id);
      setActiveRun(res.data);
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to refresh execution status.') });
    }
  };

  const filteredPlans = testPlans.filter((p) =>
    selectedAppId ? Number(p.applicationId) === Number(selectedAppId) : true
  );
  const selectedAppObj = apps.find((a) => Number(a.id) === Number(selectedAppId));
  const selectedPlanObj = testPlans.find((p) => Number(p.id) === Number(selectedTestId));

  const activeStatusUpper = (activeRun?.status || '').toUpperCase();
  const isRunActive = activeStatusUpper === 'PENDING' || activeStatusUpper === 'RUNNING';

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <PlaySquare size={26} color="var(--accent-primary)" />
            Manual Performance Test Execution
          </h1>
          <p className="page-subtitle">
            Select a registered application and test configuration, review SLA parameters, and execute real Apache JMeter load tests.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={() => navigate('/tests/create')}>
            <Sliders size={15} />
            Manage Configurations
          </button>
        </div>
      </div>

      <AlertBanner
        type={alert?.type}
        message={alert?.message}
        onDismiss={() => setAlert(null)}
      />

      {/* Step 1-4: Selection, Review & Launch */}
      <div className="card" style={{ marginBottom: '1.75rem' }}>
        <div className="card-header">
          <h3 className="card-title">
            <Play size={18} color="var(--accent-primary)" />
            Execution Setup & Launch
          </h3>
          <span className="badge badge-info">Source: MANUAL_UI</span>
        </div>

        {loading ? (
          <LoadingSpinner message="Loading applications and test configurations..." />
        ) : apps.length === 0 ? (
          <EmptyState
            title="No applications registered"
            description="Register a target application and create a test configuration first."
            actionText="Register Application"
            onAction={() => navigate('/applications')}
          />
        ) : (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1.25rem', marginBottom: '1.25rem' }}>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">1. Select Application</label>
                <select
                  className="form-select"
                  value={selectedAppId}
                  onChange={(e) => handleAppChange(e.target.value)}
                  disabled={starting || isRunActive}
                >
                  {apps.map((app) => (
                    <option key={app.id} value={app.id}>
                      {app.name} ({app.targetUrl})
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">2. Select Test Configuration</label>
                <select
                  className="form-select"
                  value={selectedTestId}
                  onChange={(e) => setSelectedTestId(e.target.value)}
                  disabled={starting || isRunActive || filteredPlans.length === 0}
                >
                  {filteredPlans.length === 0 ? (
                    <option value="">No configurations for this application</option>
                  ) : (
                    filteredPlans.map((plan) => (
                      <option key={plan.id} value={plan.id}>
                        {plan.name} — {(plan.testType || 'Load').toUpperCase()} ({plan.virtualUsers} VUs, {plan.duration}s)
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>

            {/* Step 3: Configuration Review Box */}
            {selectedPlanObj ? (
              <div
                style={{
                  padding: '1rem 1.15rem',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-color)',
                  marginBottom: '1.25rem',
                }}
              >
                <div style={{ fontSize: '0.78rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--accent-primary)', marginBottom: '0.65rem' }}>
                  3. Review Selected Configuration
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.85rem', fontSize: '0.84rem' }}>
                  <div>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Target URL & Endpoint</div>
                    <div className="mono" style={{ fontSize: '0.8rem', wordBreak: 'break-all' }}>
                      {selectedAppObj?.targetUrl} ({selectedPlanObj.targetEndpoint || '/'})
                    </div>
                  </div>
                  <div>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Scenario & Concurrency</div>
                    <div>
                      <strong>{(selectedPlanObj.testType || 'Load').toUpperCase()}</strong> &bull; {selectedPlanObj.virtualUsers} VUs
                    </div>
                  </div>
                  <div>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Timing</div>
                    <div>
                      Duration: <strong>{selectedPlanObj.duration}s</strong> &bull; Ramp-up: <strong>{selectedPlanObj.rampUp}s</strong>
                    </div>
                  </div>
                  <div>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>SLA Quality Gates</div>
                    <div style={{ fontSize: '0.78rem' }}>
                      Avg &le; {selectedPlanObj.thresholdAvgLatency ?? selectedPlanObj.thresholdMaxLatency}ms &bull; P95 &le; {selectedPlanObj.thresholdP95Latency}ms<br />
                      Err &le; {selectedPlanObj.thresholdErrorRate}% &bull; TP &ge; {selectedPlanObj.thresholdMinThroughput} req/s
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div style={{ marginBottom: '1rem' }}>
                <button className="btn btn-secondary btn-sm" onClick={() => navigate('/tests/create')}>
                  Create a Test Configuration for {selectedAppObj?.name || 'this application'}
                </button>
              </div>
            )}

            {/* Step 4: Start Test Button */}
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button
                className="btn btn-primary"
                onClick={handleStartExecution}
                disabled={starting || isRunActive || !selectedPlanObj}
                style={{ padding: '0.7rem 1.5rem' }}
              >
                <Play size={16} />
                {starting
                  ? 'Submitting Test Execution...'
                  : isRunActive
                    ? `Execution ${activeRun?.runId} (${activeStatusUpper})...`
                    : 'Start Performance Test'}
              </button>
            </div>
          </>
        )}
      </div>

      {/* Step 5-8: Live Execution Tracker (No Fake Progress / No Simulated Metrics) */}
      {activeRun && (
        <div
          className="card"
          style={{
            marginBottom: '1.75rem',
            border: `1.5px solid ${
              activeStatusUpper === 'COMPLETED'
                ? 'var(--status-success)'
                : activeStatusUpper === 'FAILED'
                  ? 'var(--status-danger)'
                  : 'var(--accent-primary)'
            }`,
          }}
        >
          <div className="card-header">
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '1.1rem', fontWeight: 700 }}>
                  Execution ID: <code style={{ color: 'var(--accent-primary)' }}>{activeRun.runId || `exec-${activeRun.id}`}</code>
                </span>
                <StatusBadge status={activeRun.status} />
                {activeRun.result?.analysis?.overallStatus && (
                  <StatusBadge status={activeRun.result.analysis.overallStatus} />
                )}
              </div>
              <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
                Scenario: <strong>{activeRun.testName}</strong> | Application: <strong>{activeRun.appName}</strong> | Source: <strong>{activeRun.executionSource}</strong>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '0.5rem' }}>
              {isRunActive && (
                <button className="btn btn-secondary btn-sm" onClick={handleManualRefresh}>
                  <RefreshCw size={13} />
                  Poll Now
                </button>
              )}
              {(activeStatusUpper === 'COMPLETED' || activeStatusUpper === 'FAILED') && (
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => navigate(`/results/${activeRun.id}`)}
                >
                  <BarChart2 size={14} />
                  View Detailed Results
                </button>
              )}
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '1rem', marginBottom: '1rem' }}>
            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Execution Status</div>
              <div style={{ fontSize: '1.1rem', fontWeight: 700, marginTop: '0.2rem' }}>{activeRun.status}</div>
            </div>
            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Started At</div>
              <div style={{ fontSize: '0.88rem', fontWeight: 600, marginTop: '0.25rem' }}>
                {activeRun.startedAt ? new Date(activeRun.startedAt).toLocaleTimeString() : 'Queued (PENDING)'}
              </div>
            </div>
            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Ended At</div>
              <div style={{ fontSize: '0.88rem', fontWeight: 600, marginTop: '0.25rem' }}>
                {activeRun.endedAt ? new Date(activeRun.endedAt).toLocaleTimeString() : (isRunActive ? 'In Progress...' : '-')}
              </div>
            </div>
            <div style={{ padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Concurrency / Duration</div>
              <div style={{ fontSize: '0.95rem', fontWeight: 700, marginTop: '0.2rem', color: 'var(--accent-primary)' }}>
                {activeRun.virtualUsers} VUs / {activeRun.duration || '-'}s
              </div>
            </div>
          </div>

          {activeRun.failureReason && (
            <div
              style={{
                padding: '0.75rem 1rem',
                background: 'var(--status-danger-bg)',
                border: '1px solid rgba(244, 63, 94, 0.3)',
                borderRadius: 6,
                color: 'var(--status-danger)',
                fontSize: '0.85rem',
                marginBottom: '1rem',
              }}
            >
              <strong>Failure Reason:</strong> {activeRun.failureReason}
            </div>
          )}

          {activeRun.result && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.85rem', marginBottom: '1rem' }}>
              <div style={{ padding: '0.7rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Total Requests</div>
                <div className="mono" style={{ fontSize: '1.1rem', fontWeight: 700 }}>{activeRun.result.totalRequests}</div>
              </div>
              <div style={{ padding: '0.7rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Avg Latency</div>
                <div className="mono" style={{ fontSize: '1.1rem', fontWeight: 700 }}>{activeRun.result.avgResponseTime} ms</div>
              </div>
              <div style={{ padding: '0.7rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>P95 Latency</div>
                <div className="mono" style={{ fontSize: '1.1rem', fontWeight: 700 }}>{activeRun.result.p95} ms</div>
              </div>
              <div style={{ padding: '0.7rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Throughput</div>
                <div className="mono" style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--status-success)' }}>{activeRun.result.throughput} req/s</div>
              </div>
              <div style={{ padding: '0.7rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Error Rate</div>
                <div className="mono" style={{ fontSize: '1.1rem', fontWeight: 700 }}>{activeRun.result.errorRate}%</div>
              </div>
            </div>
          )}

          {activeRun.logs && (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: '0.4rem' }}>
                <Terminal size={13} />
                Backend JMeter Execution Logs
              </div>
              <pre
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 6,
                  padding: '0.85rem',
                  fontSize: '0.76rem',
                  maxHeight: 200,
                  overflowY: 'auto',
                  color: 'var(--text-secondary)',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {activeRun.logs}
              </pre>
            </div>
          )}
        </div>
      )}

      {/* Recent Execution Quick Table */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">
            <Clock size={18} color="var(--accent-primary)" />
            Recent Executions
          </h3>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/history')}>
            Open Execution History
          </button>
        </div>

        {recentExecutions.length === 0 ? (
          <EmptyState
            title="No executions recorded yet"
            description="Start a performance test above to run JMeter and persist metrics."
          />
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Execution ID</th>
                  <th>Source</th>
                  <th>Test Configuration</th>
                  <th>Application</th>
                  <th>Avg Latency</th>
                  <th>P95 Latency</th>
                  <th>Throughput</th>
                  <th>Error Rate</th>
                  <th>Status</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {recentExecutions.map((exec) => (
                  <tr key={exec.id}>
                    <td>
                      <code style={{ fontSize: '0.8rem', fontWeight: 600 }}>{exec.runId || `exec-${exec.id}`}</code>
                    </td>
                    <td>
                      <span className={`badge ${exec.executionSource === 'JENKINS_CI' ? 'badge-info' : 'badge-neutral'}`}>
                        {exec.executionSource}
                      </span>
                    </td>
                    <td style={{ fontWeight: 600 }}>{exec.testName}</td>
                    <td>{exec.appName}</td>
                    <td className="mono">{exec.result?.avgResponseTime !== undefined ? `${exec.result.avgResponseTime} ms` : '-'}</td>
                    <td className="mono">{exec.result?.p95 !== undefined ? `${exec.result.p95} ms` : '-'}</td>
                    <td className="mono">{exec.result?.throughput !== undefined ? `${exec.result.throughput} req/s` : '-'}</td>
                    <td className="mono">{exec.result?.errorRate !== undefined ? `${exec.result.errorRate}%` : '-'}</td>
                    <td>
                      <StatusBadge status={exec.status} />
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => navigate(`/results/${exec.id}`)}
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

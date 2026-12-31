import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FilePlus2,
  Users,
  Timer,
  TrendingUp,
  AlertTriangle,
  Play,
  Layers,
  Sliders,
  Trash2,
  Edit2,
  Save,
  X,
} from 'lucide-react';
import AlertBanner from '../../components/common/AlertBanner';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import Modal from '../../components/common/Modal';
import {
  getApplications,
  getTestPlans,
  createTestPlan,
  updateTestPlan,
  deleteTestPlan,
  extractApiError,
} from '../../services/api';

const testTypeDescriptions = {
  Load: {
    label: 'LOAD',
    title: 'LOAD Test (Baseline & Peak Concurrency)',
    description: 'Simulates normal and peak steady-state traffic over the configured duration.',
    color: '#3b82f6',
  },
  Stress: {
    label: 'STRESS',
    title: 'STRESS Test (Capacity & Saturation)',
    description: 'Pushes concurrency beyond expected limits to reveal latency degradation and failure points.',
    color: '#f59e0b',
  },
  Spike: {
    label: 'SPIKE',
    title: 'SPIKE Test (Sudden Burst Surge)',
    description: 'Injects rapid virtual user bursts with short ramp-up to verify elasticity and recovery.',
    color: '#ef4444',
  },
};

const defaultFormState = {
  appId: '',
  name: '',
  targetEndpoint: '/api/sample-target/',
  testType: 'Load',
  virtualUsers: 10,
  duration: 15,
  rampUp: 2,
  thresholdAvgLatency: 500,
  thresholdP95Latency: 800,
  thresholdErrorRate: 1.0,
  thresholdMinThroughput: 1.0,
};

const CreateTestPage = () => {
  const navigate = useNavigate();
  const [apps, setApps] = useState([]);
  const [testPlans, setTestPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [editingPlanId, setEditingPlanId] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [alert, setAlert] = useState(null);
  const [formData, setFormData] = useState(defaultFormState);
  const [errors, setErrors] = useState({});

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [appRes, planRes] = await Promise.all([
        getApplications(),
        getTestPlans(),
      ]);
      const loadedApps = Array.isArray(appRes.data) ? appRes.data : [];
      const loadedPlans = Array.isArray(planRes.data) ? planRes.data : [];
      setApps(loadedApps);
      setTestPlans(loadedPlans);
      if (loadedApps.length > 0) {
        setFormData((prev) => ({
          ...prev,
          appId: prev.appId || loadedApps[0].id,
        }));
      }
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to load applications or test configurations.') });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, []);

  const handleChange = (e) => {
    const { name, value, type } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: type === 'number' ? (value === '' ? '' : Number(value)) : value,
    }));
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: '' }));
    }
  };

  const validate = () => {
    const newErrors = {};
    if (!formData.appId) newErrors.appId = 'Please select a target application.';
    if (!formData.name.trim()) newErrors.name = 'Configuration name is required.';
    if (!formData.targetEndpoint.trim()) {
      newErrors.targetEndpoint = 'Target endpoint path is required (e.g. /api/sample-target/).';
    } else if (!formData.targetEndpoint.trim().startsWith('/')) {
      newErrors.targetEndpoint = 'Target endpoint must start with "/".';
    }

    const vus = Number(formData.virtualUsers);
    const dur = Number(formData.duration);
    const ramp = Number(formData.rampUp);
    const avgLat = Number(formData.thresholdAvgLatency);
    const p95Lat = Number(formData.thresholdP95Latency);
    const errRate = Number(formData.thresholdErrorRate);
    const minTp = Number(formData.thresholdMinThroughput);

    if (!Number.isInteger(vus) || vus < 1 || vus > 50000) {
      newErrors.virtualUsers = 'Virtual users must be an integer between 1 and 50,000.';
    }
    if (!Number.isInteger(dur) || dur < 10 || dur > 3600) {
      newErrors.duration = 'Duration must be between 10 and 3,600 seconds.';
    }
    if (Number.isNaN(ramp) || ramp < 0 || ramp >= dur) {
      newErrors.rampUp = 'Ramp-up period must be >= 0 and strictly less than test duration.';
    }
    if (Number.isNaN(avgLat) || avgLat <= 0) {
      newErrors.thresholdAvgLatency = 'Maximum average latency must be greater than 0 ms.';
    }
    if (Number.isNaN(p95Lat) || p95Lat <= 0) {
      newErrors.thresholdP95Latency = 'Maximum P95 latency must be greater than 0 ms.';
    } else if (p95Lat < avgLat) {
      newErrors.thresholdP95Latency = 'Maximum P95 latency should be >= maximum average latency.';
    }
    if (Number.isNaN(errRate) || errRate < 0 || errRate > 100) {
      newErrors.thresholdErrorRate = 'Maximum error rate must be between 0% and 100%.';
    }
    if (Number.isNaN(minTp) || minTp < 0) {
      newErrors.thresholdMinThroughput = 'Minimum throughput must be 0 or greater (req/s).';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setSubmitting(true);
    setAlert(null);
    const payload = {
      appId: Number(formData.appId),
      name: formData.name.trim(),
      targetEndpoint: formData.targetEndpoint.trim(),
      testType: formData.testType,
      virtualUsers: Number(formData.virtualUsers),
      duration: Number(formData.duration),
      rampUp: Number(formData.rampUp),
      thresholdAvgLatency: Number(formData.thresholdAvgLatency),
      thresholdMaxLatency: Math.round(Number(formData.thresholdAvgLatency)),
      thresholdP95Latency: Number(formData.thresholdP95Latency),
      thresholdErrorRate: Number(formData.thresholdErrorRate),
      thresholdMinThroughput: Number(formData.thresholdMinThroughput),
    };

    try {
      if (editingPlanId) {
        await updateTestPlan(editingPlanId, payload);
        setAlert({ type: 'success', message: `Test configuration "${payload.name}" updated.` });
        setEditingPlanId(null);
      } else {
        await createTestPlan(payload);
        setAlert({ type: 'success', message: `Test configuration "${payload.name}" saved and ready for execution.` });
      }
      setFormData({
        ...defaultFormState,
        appId: apps[0]?.id || '',
      });
      await fetchAll();
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to save test configuration.') });
    } finally {
      setSubmitting(false);
    }
  };

  const handleEditPlan = (plan) => {
    setEditingPlanId(plan.id);
    setFormData({
      appId: plan.applicationId || apps.find((a) => a.name === plan.appName)?.id || '',
      name: plan.name,
      targetEndpoint: plan.targetEndpoint || '/',
      testType: plan.testType || 'Load',
      virtualUsers: plan.virtualUsers,
      duration: plan.duration,
      rampUp: plan.rampUp,
      thresholdAvgLatency: plan.thresholdAvgLatency ?? plan.thresholdMaxLatency ?? 500,
      thresholdP95Latency: plan.thresholdP95Latency ?? 800,
      thresholdErrorRate: plan.thresholdErrorRate ?? 1.0,
      thresholdMinThroughput: plan.thresholdMinThroughput ?? 1.0,
    });
    setErrors({});
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCancelEdit = () => {
    setEditingPlanId(null);
    setFormData({ ...defaultFormState, appId: apps[0]?.id || '' });
    setErrors({});
  };

  const handleDeletePlan = async () => {
    if (!deleteTarget) return;
    try {
      await deleteTestPlan(deleteTarget.id);
      setAlert({ type: 'warning', message: `Test configuration "${deleteTarget.name}" deleted.` });
      setDeleteTarget(null);
      if (editingPlanId === deleteTarget.id) {
        handleCancelEdit();
      }
      fetchAll();
    } catch (err) {
      setDeleteTarget(null);
      setAlert({ type: 'danger', message: extractApiError(err, 'Unable to delete test configuration.') });
    }
  };

  if (loading) {
    return <LoadingSpinner message="Loading applications and test configurations..." />;
  }

  const selectedAppObj = apps.find((a) => Number(a.id) === Number(formData.appId));

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <FilePlus2 size={26} color="var(--accent-primary)" />
            Performance Test Configuration
          </h1>
          <p className="page-subtitle">
            Define workload parameters, target endpoints, and SLA quality-gate thresholds for JMeter runs.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={() => navigate('/execution')}>
            <Play size={15} />
            Go to Test Execution
          </button>
        </div>
      </div>

      <AlertBanner
        type={alert?.type}
        message={alert?.message}
        onDismiss={() => setAlert(null)}
      />

      {apps.length === 0 && (
        <div
          style={{
            padding: '1.25rem',
            background: 'var(--status-warning-bg)',
            border: '1px solid rgba(245, 158, 11, 0.3)',
            borderRadius: 'var(--radius-md)',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '1rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', color: 'var(--status-warning)' }}>
            <AlertTriangle size={20} />
            <span>Register at least one application before creating a test configuration.</span>
          </div>
          <button className="btn btn-primary btn-sm" onClick={() => navigate('/applications')}>
            Register Application First
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit} style={{ marginBottom: '2rem' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.5rem' }}>
          {/* Left Column: Application, Endpoint & Scenario */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">
                <Layers size={18} color="var(--accent-primary)" />
                {editingPlanId ? 'Edit Scenario & Target' : 'Target Application & Scenario'}
              </h3>
              {editingPlanId && (
                <button type="button" className="btn btn-secondary btn-sm" onClick={handleCancelEdit}>
                  <X size={13} />
                  Cancel Edit
                </button>
              )}
            </div>

            <div className="form-group">
              <label className="form-label">
                Target Application <span className="required">*</span>
              </label>
              <select
                name="appId"
                className="form-select"
                value={formData.appId}
                onChange={handleChange}
              >
                {apps.map((app) => (
                  <option key={app.id} value={app.id}>
                    {app.name} ({app.targetUrl})
                  </option>
                ))}
              </select>
              {errors.appId && <div className="form-error">{errors.appId}</div>}
              {selectedAppObj && (
                <div className="form-helper mono">
                  Base Target URL: {selectedAppObj.targetUrl}
                </div>
              )}
            </div>

            <div className="form-group">
              <label className="form-label">
                Target Endpoint Path <span className="required">*</span>
              </label>
              <input
                type="text"
                name="targetEndpoint"
                className="form-input mono"
                placeholder="/api/sample-target/"
                value={formData.targetEndpoint}
                onChange={handleChange}
              />
              {errors.targetEndpoint && <div className="form-error">{errors.targetEndpoint}</div>}
              <div className="form-helper">
                Relative HTTP path tested when base URL does not specify a full path.
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">
                Configuration Name <span className="required">*</span>
              </label>
              <input
                type="text"
                name="name"
                className="form-input"
                placeholder="e.g., Sample Target Steady Load"
                value={formData.name}
                onChange={handleChange}
              />
              {errors.name && <div className="form-error">{errors.name}</div>}
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label">Test Scenario</label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.65rem' }}>
                {['Load', 'Stress', 'Spike'].map((type) => {
                  const isSelected = formData.testType === type;
                  return (
                    <button
                      key={type}
                      type="button"
                      onClick={() => setFormData({ ...formData, testType: type })}
                      style={{
                        padding: '0.65rem 0.5rem',
                        borderRadius: 'var(--radius-sm)',
                        border: `1.5px solid ${isSelected ? 'var(--accent-primary)' : 'var(--border-color)'}`,
                        backgroundColor: isSelected ? 'rgba(6, 182, 212, 0.12)' : 'var(--bg-surface)',
                        color: isSelected ? 'var(--accent-primary)' : 'var(--text-secondary)',
                        fontWeight: 700,
                        fontSize: '0.85rem',
                        cursor: 'pointer',
                      }}
                    >
                      {testTypeDescriptions[type].label}
                    </button>
                  );
                })}
              </div>
              <div
                style={{
                  marginTop: '0.75rem',
                  padding: '0.75rem',
                  borderRadius: 6,
                  backgroundColor: 'var(--bg-tertiary)',
                  fontSize: '0.8rem',
                  color: 'var(--text-secondary)',
                  borderLeft: `3px solid ${testTypeDescriptions[formData.testType].color}`,
                }}
              >
                <strong>{testTypeDescriptions[formData.testType].title}:</strong>{' '}
                {testTypeDescriptions[formData.testType].description}
              </div>
            </div>
          </div>

          {/* Right Column: Workload & All 4 Canonical SLA Thresholds */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">
                <Sliders size={18} color="#10b981" />
                Workload Profile & SLA Thresholds
              </h3>
            </div>

            <div className="form-group">
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                <label className="form-label" style={{ marginBottom: 0 }}>
                  <Users size={15} style={{ display: 'inline', marginRight: 4 }} />
                  Virtual Users (Threads) <span className="required">*</span>
                </label>
                <span className="mono" style={{ fontWeight: 700, color: 'var(--accent-primary)' }}>
                  {formData.virtualUsers || 0} VUs
                </span>
              </div>
              <input
                type="number"
                name="virtualUsers"
                min="1"
                max="50000"
                className="form-input"
                value={formData.virtualUsers}
                onChange={handleChange}
              />
              {errors.virtualUsers && <div className="form-error">{errors.virtualUsers}</div>}
              <div className="form-helper">Number of concurrent JMeter threads (1 – 50,000).</div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div className="form-group">
                <label className="form-label">
                  <Timer size={14} style={{ display: 'inline', marginRight: 4 }} />
                  Duration (sec) <span className="required">*</span>
                </label>
                <input
                  type="number"
                  name="duration"
                  min="10"
                  max="3600"
                  className="form-input"
                  value={formData.duration}
                  onChange={handleChange}
                />
                {errors.duration && <div className="form-error">{errors.duration}</div>}
                <div className="form-helper">Minimum 10 seconds.</div>
              </div>

              <div className="form-group">
                <label className="form-label">
                  <TrendingUp size={14} style={{ display: 'inline', marginRight: 4 }} />
                  Ramp-Up Period (sec)
                </label>
                <input
                  type="number"
                  name="rampUp"
                  min="0"
                  className="form-input"
                  value={formData.rampUp}
                  onChange={handleChange}
                />
                {errors.rampUp && <div className="form-error">{errors.rampUp}</div>}
                <div className="form-helper">Must be less than duration.</div>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div className="form-group">
                <label className="form-label">Max Average Latency (ms)</label>
                <input
                  type="number"
                  step="1"
                  name="thresholdAvgLatency"
                  className="form-input"
                  value={formData.thresholdAvgLatency}
                  onChange={handleChange}
                />
                {errors.thresholdAvgLatency && <div className="form-error">{errors.thresholdAvgLatency}</div>}
                <div className="form-helper">Triggers R-LAT-02 warning if exceeded.</div>
              </div>

              <div className="form-group">
                <label className="form-label">Max P95 Latency (ms)</label>
                <input
                  type="number"
                  step="1"
                  name="thresholdP95Latency"
                  className="form-input"
                  value={formData.thresholdP95Latency}
                  onChange={handleChange}
                />
                {errors.thresholdP95Latency && <div className="form-error">{errors.thresholdP95Latency}</div>}
                <div className="form-helper">Triggers R-LAT-03 (&gt;1x) / R-LAT-01 (&gt;1.5x).</div>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Max Error Rate (%)</label>
                <input
                  type="number"
                  step="0.1"
                  name="thresholdErrorRate"
                  className="form-input"
                  value={formData.thresholdErrorRate}
                  onChange={handleChange}
                />
                {errors.thresholdErrorRate && <div className="form-error">{errors.thresholdErrorRate}</div>}
                <div className="form-helper">Triggers R-ERR-01 critical if exceeded.</div>
              </div>

              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Min Throughput (req/s)</label>
                <input
                  type="number"
                  step="0.1"
                  name="thresholdMinThroughput"
                  className="form-input"
                  value={formData.thresholdMinThroughput}
                  onChange={handleChange}
                />
                {errors.thresholdMinThroughput && <div className="form-error">{errors.thresholdMinThroughput}</div>}
                <div className="form-helper">Triggers R-TP-01 warning if below limit.</div>
              </div>
            </div>
          </div>
        </div>

        {/* Save Bar */}
        <div
          className="card"
          style={{
            marginTop: '1.25rem',
            backgroundColor: 'var(--bg-tertiary)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '1rem',
          }}
        >
          <div>
            <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>JMeter Execution Profile Preview</div>
            <div className="mono" style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              -Jthreads={formData.virtualUsers || 0} -Jrampup={formData.rampUp || 0} -Jduration={formData.duration || 0} -Jtarget_path={formData.targetEndpoint || '/'}
            </div>
          </div>
          <div style={{ display: 'flex', gap: '0.75rem' }}>
            {editingPlanId && (
              <button type="button" className="btn btn-secondary" onClick={handleCancelEdit}>
                Cancel Edit
              </button>
            )}
            <button type="submit" className="btn btn-primary" disabled={submitting || apps.length === 0}>
              <Save size={15} />
              {submitting ? 'Saving...' : editingPlanId ? 'Update Configuration' : 'Save Test Configuration'}
            </button>
          </div>
        </div>
      </form>

      {/* Saved Test Configurations Table */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">
            <Sliders size={18} color="var(--accent-primary)" />
            Saved Test Configurations ({testPlans.length})
          </h3>
        </div>

        {testPlans.length === 0 ? (
          <EmptyState
            title="No test configurations created yet"
            description="Fill out the form above to configure your first performance benchmark scenario."
          />
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Application</th>
                  <th>Endpoint</th>
                  <th>Scenario</th>
                  <th>Workload</th>
                  <th>SLA Thresholds</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {testPlans.map((plan) => (
                  <tr key={plan.id}>
                    <td style={{ fontWeight: 600 }}>{plan.name}</td>
                    <td>{plan.appName || plan.applicationName}</td>
                    <td><code style={{ fontSize: '0.8rem' }}>{plan.targetEndpoint || '/'}</code></td>
                    <td>
                      <span className="badge badge-info">{(plan.testType || 'Load').toUpperCase()}</span>
                    </td>
                    <td className="mono" style={{ fontSize: '0.82rem' }}>
                      {plan.virtualUsers} VUs &bull; {plan.duration}s (ramp {plan.rampUp}s)
                    </td>
                    <td style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      Avg &le; {plan.thresholdAvgLatency ?? plan.thresholdMaxLatency}ms | P95 &le; {plan.thresholdP95Latency}ms | Err &le; {plan.thresholdErrorRate}% | TP &ge; {plan.thresholdMinThroughput} rps
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '0.4rem' }}>
                        <button
                          className="btn btn-primary btn-sm"
                          onClick={() => navigate(`/execution?testId=${plan.id}`)}
                          title="Run this configuration"
                        >
                          <Play size={12} />
                          Run
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleEditPlan(plan)}
                          title="Edit configuration"
                        >
                          <Edit2 size={12} />
                        </button>
                        <button
                          className="btn btn-danger btn-sm"
                          onClick={() => setDeleteTarget(plan)}
                          title="Delete configuration"
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Confirm Configuration Deletion"
        footer={
          <>
            <button className="btn btn-secondary" onClick={() => setDeleteTarget(null)}>Cancel</button>
            <button className="btn btn-danger" onClick={handleDeletePlan}>Delete Configuration</button>
          </>
        }
      >
        <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
          Delete test configuration <strong>{deleteTarget?.name}</strong>? Associated historical executions will also be removed unless an execution is currently RUNNING.
        </p>
      </Modal>
    </div>
  );
};

export default CreateTestPage;

import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FilePlus2,
  Users,
  Timer,
  Zap,
  TrendingUp,
  AlertTriangle,
  Play,
  Layers,
  Sliders,
  CheckCircle2,
} from 'lucide-react';
import AlertBanner from '../../components/common/AlertBanner';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import { getApplications, createTestPlan } from '../../services/api';

const testTypeDescriptions = {
  Load: {
    title: 'Load Test (Standard)',
    description: 'Simulates normal and expected peak production traffic over sustained duration to verify stability.',
    color: '#3b82f6',
  },
  Stress: {
    title: 'Stress Test (Saturation)',
    description: 'Pushes concurrency beyond standard capacity limits to identify bottlenecks and system failure thresholds.',
    color: '#f59e0b',
  },
  Spike: {
    title: 'Spike Test (Surge)',
    description: 'Injects sudden surges of immense virtual users with near-zero ramp-up to evaluate elasticity.',
    color: '#ef4444',
  },
};

const CreateTestPage = () => {
  const navigate = useNavigate();
  const [apps, setApps] = useState([]);
  const [loadingApps, setLoadingApps] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [alert, setAlert] = useState(null);

  const [formData, setFormData] = useState({
    appId: '',
    name: '',
    testType: 'Load',
    virtualUsers: 250,
    duration: 180, // seconds
    rampUp: 30, // seconds
    thresholdMaxLatency: 300, // ms
    thresholdErrorRate: 1.0, // %
  });

  const [errors, setErrors] = useState({});

  useEffect(() => {
    const fetchApps = async () => {
      try {
        const res = await getApplications();
        const loadedApps = res.data || [];
        setApps(loadedApps);
        if (loadedApps.length > 0) {
          setFormData((prev) => ({ ...prev, appId: loadedApps[0].id }));
        }
      } catch (err) {
        setAlert({ type: 'danger', message: 'Failed to load registered applications.' });
      } finally {
        setLoadingApps(false);
      }
    };
    fetchApps();
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: e.target.type === 'number' ? Number(value) : value,
    }));
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: '' }));
    }
  };

  const validate = () => {
    const newErrors = {};
    if (!formData.appId) newErrors.appId = 'Please select a target application.';
    if (!formData.name.trim()) newErrors.name = 'Test scenario name is required.';
    if (formData.virtualUsers < 1 || formData.virtualUsers > 20000) {
      newErrors.virtualUsers = 'Virtual users must be between 1 and 20,000.';
    }
    if (formData.duration < 10) newErrors.duration = 'Minimum test duration is 10 seconds.';
    if (formData.rampUp < 0 || formData.rampUp >= formData.duration) {
      newErrors.rampUp = 'Ramp-up period must be less than total test duration.';
    }
    if (formData.thresholdMaxLatency < 10) {
      newErrors.thresholdMaxLatency = 'Max response threshold must be at least 10 ms.';
    }
    if (formData.thresholdErrorRate < 0 || formData.thresholdErrorRate > 100) {
      newErrors.thresholdErrorRate = 'Error rate threshold must be between 0% and 100%.';
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setSubmitting(true);
    try {
      const payload = {
        appId: Number(formData.appId),
        name: formData.name,
        testType: formData.testType,
        virtualUsers: formData.virtualUsers,
        duration: formData.duration,
        rampUp: formData.rampUp,
        thresholdMaxLatency: formData.thresholdMaxLatency,
        thresholdErrorRate: formData.thresholdErrorRate,
      };
      await createTestPlan(payload);
      setAlert({
        type: 'success',
        message: `Performance test plan "${formData.name}" created successfully! Redirecting to execution hub...`,
      });
      setTimeout(() => {
        navigate('/execution');
      }, 1200);
    } catch (err) {
      setAlert({ type: 'danger', message: 'Failed to save test configuration.' });
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingApps) {
    return <LoadingSpinner message="Loading target applications..." />;
  }

  const selectedAppObj = apps.find((a) => a.id === formData.appId);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <FilePlus2 size={26} color="var(--accent-primary)" />
            Configure Performance Test Scenario
          </h1>
          <p className="page-subtitle">
            Define virtual user profiles, ramp-up curves, and Apache JMeter SLA threshold criteria.
          </p>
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
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', color: 'var(--status-warning)' }}>
            <AlertTriangle size={20} />
            <span>You need at least one registered application before creating a test plan.</span>
          </div>
          <button className="btn btn-primary btn-sm" onClick={() => navigate('/applications')}>
            Register Application First
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.5rem' }}>
          {/* Left Column: Basic & Scenario Setup */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">
                <Layers size={18} color="var(--accent-primary)" />
                Target & Scenario Configuration
              </h3>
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
                <div className="form-helper" style={{ fontFamily: 'monospace' }}>
                  Target: {selectedAppObj.targetUrl}
                </div>
              )}
            </div>

            <div className="form-group">
              <label className="form-label">
                Test Plan Name <span className="required">*</span>
              </label>
              <input
                type="text"
                name="name"
                className="form-input"
                placeholder="e.g., Black Friday Peak Traffic Simulation"
                value={formData.name}
                onChange={handleChange}
              />
              {errors.name && <div className="form-error">{errors.name}</div>}
            </div>

            <div className="form-group">
              <label className="form-label">Test Archetype</label>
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
                        backgroundColor: isSelected ? 'rgba(37, 99, 235, 0.1)' : 'var(--bg-surface)',
                        color: isSelected ? 'var(--accent-primary)' : 'var(--text-secondary)',
                        fontWeight: 600,
                        fontSize: '0.85rem',
                        cursor: 'pointer',
                        transition: 'all var(--transition-fast)',
                      }}
                    >
                      {type}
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

          {/* Right Column: Workload Profiles & SLA Thresholds */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">
                <Sliders size={18} color="#10b981" />
                Workload Parameters & Thresholds
              </h3>
            </div>

            {/* Virtual Users */}
            <div className="form-group">
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                <label className="form-label" style={{ marginBottom: 0 }}>
                  <Users size={15} style={{ display: 'inline', marginRight: 4 }} />
                  Virtual Users (Threads)
                </label>
                <span style={{ fontWeight: 700, color: 'var(--accent-primary)' }}>
                  {formData.virtualUsers} VUs
                </span>
              </div>
              <input
                type="range"
                min="10"
                max="5000"
                step="10"
                value={formData.virtualUsers}
                onChange={(e) => setFormData({ ...formData, virtualUsers: Number(e.target.value) })}
                style={{ width: '100%', accentColor: 'var(--accent-primary)', marginBottom: '0.4rem' }}
              />
              <input
                type="number"
                name="virtualUsers"
                className="form-input"
                value={formData.virtualUsers}
                onChange={handleChange}
              />
              {errors.virtualUsers && <div className="form-error">{errors.virtualUsers}</div>}
            </div>

            {/* Timing: Duration & Ramp-Up */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div className="form-group">
                <label className="form-label">
                  <Timer size={14} style={{ display: 'inline', marginRight: 4 }} />
                  Duration (sec)
                </label>
                <input
                  type="number"
                  name="duration"
                  className="form-input"
                  value={formData.duration}
                  onChange={handleChange}
                />
                {errors.duration && <div className="form-error">{errors.duration}</div>}
                <div className="form-helper">e.g. 180s = 3 mins</div>
              </div>

              <div className="form-group">
                <label className="form-label">
                  <TrendingUp size={14} style={{ display: 'inline', marginRight: 4 }} />
                  Ramp-Up (sec)
                </label>
                <input
                  type="number"
                  name="rampUp"
                  className="form-input"
                  value={formData.rampUp}
                  onChange={handleChange}
                />
                {errors.rampUp && <div className="form-error">{errors.rampUp}</div>}
                <div className="form-helper">TimeToReachMaxVUs</div>
              </div>
            </div>

            {/* Thresholds */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginTop: '0.5rem' }}>
              <div className="form-group">
                <label className="form-label">Max Latency SLA (ms)</label>
                <input
                  type="number"
                  name="thresholdMaxLatency"
                  className="form-input"
                  placeholder="300"
                  value={formData.thresholdMaxLatency}
                  onChange={handleChange}
                />
                {errors.thresholdMaxLatency && <div className="form-error">{errors.thresholdMaxLatency}</div>}
                <div className="form-helper">Pass if Avg &le; Limit</div>
              </div>

              <div className="form-group">
                <label className="form-label">Max Error Rate (%)</label>
                <input
                  type="number"
                  step="0.1"
                  name="thresholdErrorRate"
                  className="form-input"
                  placeholder="1.0"
                  value={formData.thresholdErrorRate}
                  onChange={handleChange}
                />
                {errors.thresholdErrorRate && <div className="form-error">{errors.thresholdErrorRate}</div>}
                <div className="form-helper">Pass if Error &le; Limit</div>
              </div>
            </div>
          </div>
        </div>

        {/* JMeter CLI Plan Preview Bar */}
        <div
          className="card"
          style={{
            marginTop: '1.5rem',
            backgroundColor: 'var(--bg-tertiary)',
            border: '1px solid var(--border-color)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
            <div>
              <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                Generated JMeter CLI Execution Profile
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'monospace', marginTop: '0.2rem' }}>
                jmeter -n -t plan.jmx -Jthreads={formData.virtualUsers} -Jrampup={formData.rampUp} -Jduration={formData.duration} -l results.jtl
              </div>
            </div>

            <div style={{ display: 'flex', gap: '0.75rem' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate('/applications')}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting || apps.length === 0}
              >
                <Play size={16} />
                {submitting ? 'Generating Plan...' : 'Save & Prepare Execution'}
              </button>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
};

export default CreateTestPage;

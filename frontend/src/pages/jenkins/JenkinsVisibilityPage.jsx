import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  GitBranch,
  RefreshCw,
  BarChart2,
  FileText,
  Calendar,
  ShieldCheck,
  Lightbulb,
} from 'lucide-react';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getExecutions, getReports, extractApiError } from '../../services/api';

const JenkinsVisibilityPage = () => {
  const navigate = useNavigate();
  const [ciExecutions, setCiExecutions] = useState([]);
  const [ciReports, setCiReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadJenkinsData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [execRes, repRes] = await Promise.all([
        getExecutions({ source: 'JENKINS_CI', page: 1, page_size: 20 }),
        getReports({ source: 'JENKINS_CI' }),
      ]);
      setCiExecutions(Array.isArray(execRes.data) ? execRes.data : []);
      setCiReports(Array.isArray(repRes.data) ? repRes.data : []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load Jenkins CI execution records.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadJenkinsData();
  }, [loadJenkinsData]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <GitBranch size={26} color="var(--accent-primary)" />
            Jenkins CI/CD Integration Visibility
          </h1>
          <p className="page-subtitle">
            Persisted performance benchmark runs triggered by the Jenkins pipeline (`evaluate_ci_performance`).
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={loadJenkinsData}>
            <RefreshCw size={15} />
            Refresh
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/reports')}>
            <FileText size={15} />
            Open Reports Archive
          </button>
        </div>
      </div>

      <AlertBanner type="danger" message={error} onDismiss={() => setError(null)} />

      {loading ? (
        <LoadingSpinner message="Loading Jenkins CI execution records..." />
      ) : ciExecutions.length === 0 ? (
        <EmptyState
          title="No Jenkins CI executions found"
          description="Run the Jenkins pipeline or execute 'python manage.py evaluate_ci_performance' for your registered application to populate JENKINS_CI execution records."
          actionText="View All Execution History"
          onAction={() => navigate('/history')}
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {ciExecutions.map((exec) => {
            const res = exec.result || null;
            const analysis = res?.analysis || null;
            const findings = Array.isArray(analysis?.detectedIssuesSummary) ? analysis.detectedIssuesSummary : [];
            const recs = Array.isArray(analysis?.recommendations) ? analysis.recommendations : [];
            const matchingReport = ciReports.find((r) => r.executionPk === exec.id || r.executionId === exec.runId);
            const timestamp = exec.startedAt || exec.createdAt || exec.created_at;

            return (
              <div key={exec.id} className="card">
                <div className="card-header">
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                      <code style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--accent-primary)' }}>
                        {exec.runId || `exec-${exec.id}`}
                      </code>
                      <span className="badge badge-info">{exec.executionSource}</span>
                      <StatusBadge status={exec.status} />
                      {analysis && <StatusBadge status={analysis.overallStatus} />}
                    </div>
                    <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginTop: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
                      <span>Application: <strong>{exec.appName}</strong></span>
                      <span>&bull;</span>
                      <span>Scenario: <strong>{exec.testName}</strong></span>
                      <span>&bull;</span>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
                        <Calendar size={12} />
                        {timestamp ? new Date(timestamp).toLocaleString() : '-'}
                      </span>
                    </div>
                  </div>

                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <button
                      className="btn btn-primary btn-sm"
                      onClick={() => navigate(`/results/${exec.id}`)}
                    >
                      <BarChart2 size={13} />
                      Full Results
                    </button>
                    {matchingReport && (
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => navigate('/reports')}
                      >
                        <FileText size={13} />
                        Report Ready
                      </button>
                    )}
                  </div>
                </div>

                {exec.failureReason && (
                  <div style={{ padding: '0.75rem', borderRadius: 6, background: 'var(--status-danger-bg)', color: 'var(--status-danger)', fontSize: '0.84rem', marginBottom: '0.85rem' }}>
                    <strong>Failure Reason:</strong> {exec.failureReason}
                  </div>
                )}

                {res && (
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))', gap: '0.75rem', marginBottom: '1rem' }}>
                    <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', borderRadius: 6, border: '1px solid var(--border-color)' }}>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Total Requests</div>
                      <div className="mono" style={{ fontWeight: 700 }}>{res.totalRequests}</div>
                    </div>
                    <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', borderRadius: 6, border: '1px solid var(--border-color)' }}>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Avg Latency</div>
                      <div className="mono" style={{ fontWeight: 700 }}>{res.avgResponseTime} ms</div>
                    </div>
                    <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', borderRadius: 6, border: '1px solid var(--border-color)' }}>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>P95 / P99</div>
                      <div className="mono" style={{ fontWeight: 700 }}>{res.p95} / {res.p99} ms</div>
                    </div>
                    <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', borderRadius: 6, border: '1px solid var(--border-color)' }}>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Throughput</div>
                      <div className="mono" style={{ fontWeight: 700, color: 'var(--status-success)' }}>{res.throughput} req/s</div>
                    </div>
                    <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', borderRadius: 6, border: '1px solid var(--border-color)' }}>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Error Rate</div>
                      <div className="mono" style={{ fontWeight: 700 }}>{res.errorRate}%</div>
                    </div>
                  </div>
                )}

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1rem' }}>
                  <div>
                    <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <ShieldCheck size={14} color="var(--accent-primary)" />
                      Analysis Findings ({findings.length})
                    </div>
                    {findings.length === 0 ? (
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>No analysis findings recorded.</div>
                    ) : (
                      <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: '0.35rem', fontSize: '0.8rem' }}>
                        {findings.map((f, idx) => (
                          <li key={idx} style={{ padding: '0.45rem 0.65rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                            <code>{f.rule_id}</code> [{f.severity}]: {f.title} ({f.mathematical_condition})
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div>
                    <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <Lightbulb size={14} color="#f59e0b" />
                      Recommendations ({recs.length})
                    </div>
                    {recs.length === 0 ? (
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>No recommendations recorded.</div>
                    ) : (
                      <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: '0.35rem', fontSize: '0.8rem' }}>
                        {recs.map((r) => (
                          <li key={r.id} style={{ padding: '0.45rem 0.65rem', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
                            <strong>[{r.severity}] {r.category}:</strong> {r.title}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {matchingReport && (
                  <div style={{ marginTop: '0.85rem', paddingTop: '0.7rem', borderTop: '1px solid var(--border-color)', display: 'flex', gap: '0.45rem', alignItems: 'center', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    <span>Available Reports:</span>
                    <span className={`badge ${matchingReport.hasJson ? 'badge-success' : 'badge-neutral'}`}>JSON</span>
                    <span className={`badge ${matchingReport.hasHtml ? 'badge-success' : 'badge-neutral'}`}>HTML</span>
                    <span className={`badge ${matchingReport.hasJtl ? 'badge-success' : 'badge-neutral'}`}>
                      {matchingReport.hasJtl ? 'JTL' : 'No JTL'}
                    </span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default JenkinsVisibilityPage;

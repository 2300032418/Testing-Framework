import React, { useState, useEffect } from 'react';
import {
  FileText,
  Download,
  Eye,
  Filter,
  Calendar,
  CheckCircle2,
  XCircle,
  Clock,
  Layers,
  FileCode,
  FileSpreadsheet,
  Globe,
  Sliders,
  ShieldCheck,
  Printer,
  TrendingUp,
} from 'lucide-react';
import Modal from '../../components/common/Modal';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getReports } from '../../services/api';

const ReportsPage = () => {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedReport, setSelectedReport] = useState(null);
  const [isDetailModalOpen, setIsDetailModalOpen] = useState(false);
  const [filterStatus, setFilterStatus] = useState('ALL');
  const [alert, setAlert] = useState(null);

  useEffect(() => {
    const fetchReports = async () => {
      setLoading(true);
      try {
        const res = await getReports();
        setReports(res.data || []);
      } catch (err) {
        setAlert({ type: 'danger', message: 'Failed to retrieve test execution reports.' });
      } finally {
        setLoading(false);
      }
    };
    fetchReports();
  }, []);

  const handleOpenDetail = (report) => {
    setSelectedReport(report);
    setIsDetailModalOpen(true);
  };

  const handleDownloadJSON = (report) => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(report, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute('download', `report-${report.id}-telemetry.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();

    setAlert({ type: 'success', message: `Exported JSON telemetry report for ${report.id}` });
  };

  const handleDownloadCSV = (report) => {
    const m = report.metrics || {};
    const thresholds = m.thresholds || {};
    const obsList = (m.observations || []).map(o => `[${o.status}] ${o.category}: ${o.message}`).join(' | ');

    const rows = [
      ['Section', 'Parameter', 'Value'],
      // Application Details
      ['Application Details', 'Application Name', `"${report.appName || m.app_name || ''}"`],
      ['Application Details', 'Target URL', `"${m.target_url || ''}"`],
      ['Application Details', 'Description', `"${m.app_description || ''}"`],
      // Test Configuration
      ['Test Configuration', 'Scenario Name', `"${report.testName || m.test_name || ''}"`],
      ['Test Configuration', 'Test Archetype', `"${m.test_type || 'Load'}"`],
      ['Test Configuration', 'Virtual Users (Threads)', m.virtual_users || report.virtualUsers || 0],
      ['Test Configuration', 'Configured Duration (sec)', m.duration || 0],
      ['Test Configuration', 'Actual Execution Time (sec)', m.actual_duration || m.duration || 0],
      ['Test Configuration', 'Ramp-up Time (sec)', m.ramp_up || 0],
      ['Test Configuration', 'Max Latency SLA Limit (ms)', thresholds.max_latency || 0],
      ['Test Configuration', 'Max Error Rate SLA Limit (%)', thresholds.max_error_rate || 0],
      // Performance Metrics
      ['Performance Metrics', 'Execution ID', `"${report.executionId || `exec-${report.id}`}"`],
      ['Performance Metrics', 'Status', `"${report.status}"`],
      ['Performance Metrics', 'Total Requests', m.total_requests || (m.successful_requests + m.failed_requests) || 0],
      ['Performance Metrics', 'Successful Requests', m.successful_requests !== undefined ? m.successful_requests : 0],
      ['Performance Metrics', 'Failed Requests', m.failed_requests !== undefined ? m.failed_requests : 0],
      ['Performance Metrics', 'Average Latency (ms)', m.avg_latency !== undefined ? m.avg_latency : (report.avgResponseTime || 0)],
      ['Performance Metrics', 'Minimum Latency (ms)', m.min_latency !== undefined ? m.min_latency : 0],
      ['Performance Metrics', 'Maximum Latency (ms)', m.max_latency !== undefined ? m.max_latency : 0],
      ['Performance Metrics', 'P50 Median Latency (ms)', m.p50 !== undefined ? m.p50 : 0],
      ['Performance Metrics', 'P90 Latency (ms)', m.p90 !== undefined ? m.p90 : (report.p90 || 0)],
      ['Performance Metrics', 'P95 Tail Latency (ms)', m.p95 !== undefined ? m.p95 : (report.p95 || 0)],
      ['Performance Metrics', 'Throughput (req/s)', m.throughput !== undefined ? m.throughput : (report.throughput || 0)],
      ['Performance Metrics', 'Error Rate (%)', m.error_rate !== undefined ? m.error_rate : (report.errorRate || 0)],
      ['Performance Metrics', 'Percentile Calculation Method', `"${m.percentile_method || 'Linear Interpolation Type 7'}"`],
      // SLA & Observations
      ['SLA Threshold Evaluation', 'Latency SLA Status', `"${thresholds.latency_status || 'N/A'}"`],
      ['SLA Threshold Evaluation', 'Error Rate SLA Status', `"${thresholds.error_rate_status || 'N/A'}"`],
      ['Observations', 'Performance Diagnostics', `"${obsList}"`],
      ['Timestamps', 'Execution Started At', `"${m.started_at || report.startedAt || ''}"`],
      ['Timestamps', 'Execution Ended At', `"${m.ended_at || ''}"`],
      ['Timestamps', 'Report Generated At', `"${report.generatedAt || ''}"`],
    ];

    const csvContent = 'data:text/csv;charset=utf-8,' + rows.map(r => r.join(',')).join('\n');
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', encodeURI(csvContent));
    downloadAnchor.setAttribute('download', `report-${report.id}-comprehensive.csv`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();

    setAlert({ type: 'success', message: `Exported comprehensive CSV performance report for ${report.id}` });
  };

  const handlePrintReport = () => {
    window.print();
  };

  const filteredReports = reports.filter((r) => {
    if (filterStatus === 'ALL') return true;
    return (r.status || '').toUpperCase() === filterStatus;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <FileText size={26} color="var(--accent-primary)" />
            Performance Test Reports & Diagnostic Archive
          </h1>
          <p className="page-subtitle">
            Formal performance diagnostic reports containing application details, workload profiles, SLA evaluations, and telemetry.
          </p>
        </div>
      </div>

      <AlertBanner
        type={alert?.type}
        message={alert?.message}
        onDismiss={() => setAlert(null)}
      />

      {/* Filter Toolbar */}
      <div
        className="card"
        style={{
          padding: '0.85rem 1.25rem',
          marginBottom: '1.5rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '1rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
          <Filter size={16} color="var(--text-muted)" />
          <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
            Filter by Verdict:
          </span>
          <select
            className="form-select"
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            style={{ width: 180 }}
          >
            <option value="ALL">All Outcomes</option>
            <option value="COMPLETED">Passed / Completed</option>
            <option value="FAILED_SLA">Failed / SLA Breached</option>
            <option value="RUNNING">In Progress</option>
          </select>
        </div>
        <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
          Found <strong>{filteredReports.length}</strong> archived performance reports
        </div>
      </div>

      {/* Reports Table */}
      {loading ? (
        <LoadingSpinner message="Retrieving archived performance reports..." />
      ) : filteredReports.length === 0 ? (
        <EmptyState
          title="No reports found"
          description="Execute an Apache JMeter test scenario to generate formal performance benchmark reports."
        />
      ) : (
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Report ID</th>
                <th>Scenario Name</th>
                <th>Target Service</th>
                <th>Execution Date</th>
                <th>Avg Latency</th>
                <th>P95 Latency</th>
                <th>Throughput</th>
                <th>Error Rate</th>
                <th>Outcome</th>
                <th style={{ textAlign: 'right' }}>Exports & Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredReports.map((report) => {
                const m = report.metrics || {};
                const avgLatency = m.avg_latency !== undefined ? m.avg_latency : report.avgResponseTime;
                const p95Latency = m.p95 !== undefined ? m.p95 : report.p95;
                const throughput = m.throughput !== undefined ? m.throughput : report.throughput;
                const errorRate = m.error_rate !== undefined ? m.error_rate : report.errorRate;
                const execDate = m.started_at || report.startedAt || report.generatedAt;
                const displayId = report.executionId || `report-${report.id}`;

                return (
                  <tr key={report.id}>
                    <td>
                      <code style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--accent-primary)' }}>{displayId}</code>
                    </td>
                    <td style={{ fontWeight: 600 }}>{report.testName}</td>
                    <td>{report.appName}</td>
                    <td style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                        <Calendar size={13} />
                        {execDate ? new Date(execDate).toLocaleString() : 'Recent'}
                      </div>
                    </td>
                    <td>{avgLatency ? `${avgLatency} ms` : '-'}</td>
                    <td>{p95Latency ? `${p95Latency} ms` : '-'}</td>
                    <td>{throughput ? `${throughput} req/s` : '-'}</td>
                    <td>
                      <span
                        style={{
                          color: errorRate > 1.0 ? 'var(--status-danger)' : 'var(--status-success)',
                          fontWeight: 700,
                        }}
                      >
                        {errorRate !== undefined ? `${errorRate}%` : '-'}
                      </span>
                    </td>
                    <td>
                      <StatusBadge status={report.status} />
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '0.4rem' }}>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleOpenDetail(report)}
                          title="View Full Report Summary"
                        >
                          <Eye size={13} />
                          Details
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleDownloadCSV(report)}
                          title="Export Comprehensive CSV"
                        >
                          <FileSpreadsheet size={13} color="#10b981" />
                          CSV
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleDownloadJSON(report)}
                          title="Export JSON Telemetry"
                        >
                          <FileCode size={13} color="#3b82f6" />
                          JSON
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Comprehensive Report Detail Modal */}
      <Modal
        isOpen={isDetailModalOpen}
        onClose={() => setIsDetailModalOpen(false)}
        title={`Performance Diagnostic Report: ${selectedReport?.executionId || `report-${selectedReport?.id}`}`}
        maxWidth={760}
        footer={
          <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', alignItems: 'center' }}>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => selectedReport && handleDownloadCSV(selectedReport)}
              >
                <FileSpreadsheet size={13} color="#10b981" />
                Download CSV
              </button>
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => selectedReport && handleDownloadJSON(selectedReport)}
              >
                <FileCode size={13} color="#3b82f6" />
                Download JSON
              </button>
              <button
                className="btn btn-secondary btn-sm"
                onClick={handlePrintReport}
              >
                <Printer size={13} />
                Print / Save PDF
              </button>
            </div>
            <button className="btn btn-primary btn-sm" onClick={() => setIsDetailModalOpen(false)}>
              Close
            </button>
          </div>
        }
      >
        {selectedReport && (() => {
          const m = selectedReport.metrics || {};
          const thresholds = m.thresholds || {};
          const obsList = m.observations || [];
          const vus = m.virtual_users || selectedReport.virtualUsers || '-';
          const duration = m.actual_duration || m.duration || '-';
          const rampUp = m.ramp_up || '-';
          const testType = m.test_type || 'Load';
          const targetUrl = m.target_url || '-';
          const appDesc = m.app_description || 'Target microservice';

          const totalReqs = m.total_requests || ((m.successful_requests || 0) + (m.failed_requests || 0));
          const avgLat = m.avg_latency !== undefined ? m.avg_latency : (selectedReport.avgResponseTime || 0);
          const minLat = m.min_latency !== undefined ? m.min_latency : 0;
          const maxLat = m.max_latency !== undefined ? m.max_latency : 0;
          const p50Val = m.p50 !== undefined ? m.p50 : 0;
          const p90Val = m.p90 !== undefined ? m.p90 : (selectedReport.p90 || 0);
          const p95Val = m.p95 !== undefined ? m.p95 : (selectedReport.p95 || 0);
          const tput = m.throughput !== undefined ? m.throughput : (selectedReport.throughput || 0);
          const errRate = m.error_rate !== undefined ? m.error_rate : (selectedReport.errorRate || 0);
          const succ = m.successful_requests !== undefined ? m.successful_requests : selectedReport.successfulRequests;
          const fail = m.failed_requests !== undefined ? m.failed_requests : selectedReport.failedRequests;
          const failureReason = m.failure_reason || selectedReport.failureReason;

          return (
            <div>
              {/* Top Banner */}
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  padding: '0.85rem 1rem',
                  backgroundColor: 'var(--bg-tertiary)',
                  borderRadius: 8,
                  marginBottom: '1.25rem',
                  alignItems: 'center',
                }}
              >
                <div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Scenario & Application</div>
                  <div style={{ fontWeight: 800, color: 'var(--text-primary)', fontSize: '1rem' }}>
                    {selectedReport.testName} &bull; {selectedReport.appName}
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: 2 }}>
                    Endpoint: <code style={{ color: 'var(--accent-primary)' }}>{targetUrl}</code>
                  </div>
                </div>
                <div>
                  <StatusBadge status={selectedReport.status} />
                </div>
              </div>

              {failureReason && (
                <div
                  style={{
                    padding: '0.75rem 1rem',
                    backgroundColor: 'var(--status-danger-bg)',
                    border: '1px solid rgba(239, 68, 68, 0.3)',
                    borderRadius: 6,
                    color: 'var(--status-danger)',
                    fontSize: '0.85rem',
                    marginBottom: '1.25rem',
                  }}
                >
                  <strong>SLA Failure Diagnostics:</strong> {failureReason}
                </div>
              )}

              {/* 1. Application Details & Test Configuration Grid */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '1.25rem' }}>
                <div style={{ padding: '0.85rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 8 }}>
                  <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--accent-primary)', textTransform: 'uppercase', marginBottom: '0.4rem' }}>
                    <Globe size={13} style={{ display: 'inline', marginRight: 4 }} />
                    Application Details
                  </div>
                  <div style={{ fontSize: '0.82rem', marginBottom: '0.25rem' }}>
                    <strong>Name:</strong> {selectedReport.appName}
                  </div>
                  <div style={{ fontSize: '0.82rem', marginBottom: '0.25rem', wordBreak: 'break-all' }}>
                    <strong>Target URL:</strong> {targetUrl}
                  </div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                    <strong>Description:</strong> {appDesc}
                  </div>
                </div>

                <div style={{ padding: '0.85rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 8 }}>
                  <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#f59e0b', textTransform: 'uppercase', marginBottom: '0.4rem' }}>
                    <Sliders size={13} style={{ display: 'inline', marginRight: 4 }} />
                    Test Configuration Profile
                  </div>
                  <div style={{ fontSize: '0.82rem', marginBottom: '0.25rem' }}>
                    <strong>Archetype:</strong> {testType} Test &bull; <strong>Virtual Users:</strong> {vus} VUs
                  </div>
                  <div style={{ fontSize: '0.82rem', marginBottom: '0.25rem' }}>
                    <strong>Ramp-Up:</strong> {rampUp}s &bull; <strong>Duration:</strong> {duration}s
                  </div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                    <strong>Execution Started:</strong> {m.started_at ? new Date(m.started_at).toLocaleTimeString() : 'N/A'}
                  </div>
                </div>
              </div>

              {/* 2. Threshold Evaluation Section */}
              <div style={{ padding: '0.85rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 8, marginBottom: '1.25rem' }}>
                <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#10b981', textTransform: 'uppercase', marginBottom: '0.5rem' }}>
                  <ShieldCheck size={13} style={{ display: 'inline', marginRight: 4 }} />
                  SLA Threshold Evaluation
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem' }}>
                  <div style={{ fontSize: '0.82rem', padding: '0.5rem', borderRadius: 6, background: 'var(--bg-tertiary)' }}>
                    <div>Latency Threshold: <strong>&le; {thresholds.max_latency || 300} ms</strong></div>
                    <div style={{ marginTop: '0.2rem' }}>
                      Measured Avg: <strong>{avgLat} ms</strong> &bull; Status:{' '}
                      <span style={{ fontWeight: 700, color: thresholds.latency_status === 'FAIL' ? 'var(--status-danger)' : 'var(--status-success)' }}>
                        {thresholds.latency_status || 'PASS'}
                      </span>
                    </div>
                  </div>

                  <div style={{ fontSize: '0.82rem', padding: '0.5rem', borderRadius: 6, background: 'var(--bg-tertiary)' }}>
                    <div>Error Rate Threshold: <strong>&le; {thresholds.max_error_rate !== undefined ? thresholds.max_error_rate : 1.0}%</strong></div>
                    <div style={{ marginTop: '0.2rem' }}>
                      Measured Errors: <strong>{errRate}%</strong> &bull; Status:{' '}
                      <span style={{ fontWeight: 700, color: thresholds.error_rate_status === 'FAIL' ? 'var(--status-danger)' : 'var(--status-success)' }}>
                        {thresholds.error_rate_status || 'PASS'}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* 3. All 11 Performance Metrics Grid */}
              <h4 style={{ fontSize: '0.88rem', fontWeight: 700, marginBottom: '0.65rem', color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.03em' }}>
                Measured & Calculated Performance Metrics
              </h4>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.65rem', marginBottom: '1.25rem' }}>
                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Total Requests</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700 }}>{totalReqs ? totalReqs.toLocaleString() : '-'}</div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Successful (HTTP 2xx/3xx)</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--status-success)' }}>
                    {succ ? succ.toLocaleString() : '-'}
                  </div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Failed Requests</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: fail > 0 ? 'var(--status-danger)' : 'var(--text-muted)' }}>
                    {fail !== undefined ? fail.toLocaleString() : '0'}
                  </div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Average Latency</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--accent-primary)' }}>{avgLat} ms</div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Min Latency / Max Latency</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700 }}>{minLat} ms / {maxLat} ms</div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>P50 Median Latency</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#3b82f6' }}>{p50Val} ms</div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>P90 Latency</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#f59e0b' }}>{p90Val} ms</div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>P95 Tail Latency</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#f43f5e' }}>{p95Val} ms</div>
                </div>

                <div style={{ padding: '0.65rem', background: 'var(--bg-surface)', border: '1px solid var(--border-color)', borderRadius: 6 }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Throughput Rate</div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--status-success)' }}>{tput} req/s</div>
                </div>
              </div>

              {/* 4. Performance Observations */}
              {obsList.length > 0 && (
                <div style={{ marginBottom: '1.25rem' }}>
                  <h4 style={{ fontSize: '0.88rem', fontWeight: 700, marginBottom: '0.5rem', color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.03em' }}>
                    Automated Diagnostic Observations
                  </h4>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                    {obsList.map((obs, idx) => (
                      <div
                        key={idx}
                        style={{
                          padding: '0.6rem 0.85rem',
                          borderRadius: 6,
                          fontSize: '0.8rem',
                          backgroundColor: obs.status === 'PASS' ? 'var(--status-success-bg)' : obs.status === 'WARN' ? 'var(--status-warning-bg)' : 'var(--status-danger-bg)',
                          borderLeft: `3px solid ${obs.status === 'PASS' ? 'var(--status-success)' : obs.status === 'WARN' ? 'var(--status-warning)' : 'var(--status-danger)'}`,
                        }}
                      >
                        <strong>{obs.category}:</strong> {obs.message}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', display: 'flex', justifyContent: 'space-between', borderTop: '1px solid var(--border-color)', paddingTop: '0.75rem' }}>
                <span>Methodology: {m.percentile_method || 'Linear Interpolation (NIST Type 7)'}</span>
                <span>Generated: {selectedReport.generatedAt ? new Date(selectedReport.generatedAt).toLocaleString() : 'Recent'}</span>
              </div>
            </div>
          );
        })()}
      </Modal>
    </div>
  );
};

export default ReportsPage;

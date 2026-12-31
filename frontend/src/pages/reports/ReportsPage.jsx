import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText,
  Download,
  Filter,
  Calendar,
  FileCode,
  Globe,
  FileSpreadsheet,
  ExternalLink,
  Eye,
} from 'lucide-react';
import Modal from '../../components/common/Modal';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import {
  getReports,
  getReportDetail,
  getReportHtml,
  getReportJtl,
  extractApiError,
} from '../../services/api';

const ReportsPage = () => {
  const navigate = useNavigate();
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedReport, setSelectedReport] = useState(null);
  const [htmlContent, setHtmlContent] = useState('');
  const [viewerMode, setViewerMode] = useState('summary'); // 'summary' | 'json' | 'html'
  const [isModalOpen, setIsModalOpen] = useState(false);

  const [filterSource, setFilterSource] = useState('ALL');
  const [filterStatus, setFilterStatus] = useState('ALL');
  const [alert, setAlert] = useState(null);

  const fetchReports = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (filterSource !== 'ALL') params.source = filterSource;
      if (filterStatus !== 'ALL') params.status = filterStatus;

      const res = await getReports(params);
      const list = Array.isArray(res.data) ? res.data : [];
      setReports(list);
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to retrieve test execution reports.') });
    } finally {
      setLoading(false);
    }
  }, [filterSource, filterStatus]);

  useEffect(() => {
    fetchReports();
  }, [fetchReports]);

  const handleOpenJson = async (report) => {
    setViewerMode('json');
    setSelectedReport(report);
    setIsModalOpen(true);
    try {
      const res = await getReportDetail(report.id);
      setSelectedReport(res.data);
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to fetch JSON report details.') });
    }
  };

  const handleOpenHtml = async (report) => {
    setViewerMode('html');
    setSelectedReport(report);
    setHtmlContent('');
    setIsModalOpen(true);
    try {
      const html = await getReportHtml(report.id);
      setHtmlContent(html);
    } catch (err) {
      setIsModalOpen(false);
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to retrieve HTML report.') });
    }
  };

  const handleDownloadJson = async (report) => {
    try {
      const detail = await getReportDetail(report.id);
      const blob = new Blob([JSON.stringify(detail.data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${report.executionId || `report-${report.id}`}-report.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setAlert({ type: 'success', message: `Downloaded JSON report for ${report.executionId}.` });
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to download JSON report.') });
    }
  };

  const handleDownloadHtml = async (report) => {
    try {
      const html = await getReportHtml(report.id);
      const blob = new Blob([html], { type: 'text/html' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${report.executionId || `report-${report.id}`}-report.html`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setAlert({ type: 'success', message: `Downloaded HTML report for ${report.executionId}.` });
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to download HTML report.') });
    }
  };

  const handleDownloadJtl = async (report) => {
    try {
      const blob = await getReportJtl(report.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${report.executionId || `report-${report.id}`}-results.jtl`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setAlert({ type: 'success', message: `Downloaded raw JMeter JTL for ${report.executionId}.` });
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'JMeter JTL artifact is not available for this execution.') });
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <FileText size={26} color="var(--accent-primary)" />
            Performance Reports & Artifacts
          </h1>
          <p className="page-subtitle">
            View and download persisted JSON reports, rendered HTML reports, and authorized Apache JMeter JTL telemetry files.
          </p>
        </div>
      </div>

      <AlertBanner type={alert?.type} message={alert?.message} onDismiss={() => setAlert(null)} />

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
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Filter size={15} color="var(--text-muted)" />
            <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Source:</span>
            <select
              className="form-select"
              value={filterSource}
              onChange={(e) => setFilterSource(e.target.value)}
              style={{ width: 150 }}
            >
              <option value="ALL">All Sources</option>
              <option value="MANUAL_UI">MANUAL_UI</option>
              <option value="JENKINS_CI">JENKINS_CI</option>
            </select>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Report Status:</span>
            <select
              className="form-select"
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              style={{ width: 165 }}
            >
              <option value="ALL">All Statuses</option>
              <option value="COMPLETED">COMPLETED</option>
              <option value="UNSTABLE">UNSTABLE</option>
              <option value="FAILED">FAILED</option>
            </select>
          </div>
        </div>

        <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
          Found <strong>{reports.length}</strong> report{reports.length === 1 ? '' : 's'}
        </div>
      </div>

      {/* Reports Table */}
      {loading ? (
        <LoadingSpinner message="Retrieving performance reports..." />
      ) : reports.length === 0 ? (
        <EmptyState
          title="No reports found"
          description="Execute a manual test or Jenkins CI benchmark to generate diagnostic reports."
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
                <th>Scenario / Application</th>
                <th>Generated</th>
                <th>Analysis Status</th>
                <th>Availability</th>
                <th style={{ textAlign: 'right' }}>View & Download</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((report) => {
                const displayId = report.executionId || `report-${report.id}`;

                return (
                  <tr key={report.id}>
                    <td>
                      <code style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                        {displayId}
                      </code>
                    </td>
                    <td>
                      <span className={`badge ${report.executionSource === 'JENKINS_CI' ? 'badge-info' : 'badge-neutral'}`}>
                        {report.executionSource || 'MANUAL_UI'}
                      </span>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{report.testName}</div>
                      <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>{report.appName}</div>
                    </td>
                    <td style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                        <Calendar size={13} />
                        {report.generatedAt ? new Date(report.generatedAt).toLocaleString() : '-'}
                      </div>
                    </td>
                    <td>
                      <StatusBadge status={report.overallStatus || report.status} />
                    </td>
                    <td>
                      <div style={{ display: 'inline-flex', gap: '0.3rem', flexWrap: 'wrap' }}>
                        <span className={`badge ${report.hasJson ? 'badge-success' : 'badge-neutral'}`}>JSON</span>
                        <span className={`badge ${report.hasHtml ? 'badge-success' : 'badge-neutral'}`}>HTML</span>
                        <span className={`badge ${report.hasJtl ? 'badge-success' : 'badge-neutral'}`}>
                          {report.hasJtl ? 'JTL Ready' : 'No JTL'}
                        </span>
                      </div>
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '0.4rem', flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleOpenJson(report)}
                          title="Inspect JSON Report"
                        >
                          <FileCode size={13} color="#3b82f6" />
                          JSON
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleOpenHtml(report)}
                          title="Preview HTML Report"
                        >
                          <Globe size={13} color="#06b6d4" />
                          HTML
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleDownloadJson(report)}
                          title="Download JSON"
                        >
                          <Download size={13} />
                          .json
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleDownloadHtml(report)}
                          title="Download HTML"
                        >
                          <Download size={13} />
                          .html
                        </button>
                        {report.hasJtl && (
                          <button
                            className="btn btn-secondary btn-sm"
                            onClick={() => handleDownloadJtl(report)}
                            title="Download Raw JMeter JTL"
                          >
                            <FileSpreadsheet size={13} color="#10b981" />
                            .jtl
                          </button>
                        )}
                        {report.executionPk && (
                          <button
                            className="btn btn-primary btn-sm"
                            onClick={() => navigate(`/results/${report.executionPk}`)}
                            title="Open Detailed Analysis"
                          >
                            <Eye size={13} />
                            Results
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* JSON / HTML Preview Modal */}
      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={
          viewerMode === 'html'
            ? `HTML Performance Report: ${selectedReport?.executionId || ''}`
            : `JSON Report Payload: ${selectedReport?.executionId || ''}`
        }
        maxWidth={840}
        footer={
          selectedReport && (
            <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%' }}>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button className="btn btn-secondary btn-sm" onClick={() => handleDownloadJson(selectedReport)}>
                  <Download size={13} />
                  Download JSON
                </button>
                <button className="btn btn-secondary btn-sm" onClick={() => handleDownloadHtml(selectedReport)}>
                  <Download size={13} />
                  Download HTML
                </button>
                {selectedReport.hasJtl && (
                  <button className="btn btn-secondary btn-sm" onClick={() => handleDownloadJtl(selectedReport)}>
                    <Download size={13} />
                    Download JTL
                  </button>
                )}
              </div>
              <button className="btn btn-primary btn-sm" onClick={() => setIsModalOpen(false)}>
                Close
              </button>
            </div>
          )
        }
      >
        {viewerMode === 'html' ? (
          htmlContent ? (
            <iframe
              title="HTML Performance Report"
              srcDoc={htmlContent}
              style={{
                width: '100%',
                height: '62vh',
                border: '1px solid var(--border-color)',
                borderRadius: 8,
                backgroundColor: '#ffffff',
              }}
            />
          ) : (
            <LoadingSpinner message="Rendering HTML report..." />
          )
        ) : (
          <pre
            style={{
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-color)',
              borderRadius: 8,
              padding: '1rem',
              maxHeight: '62vh',
              overflow: 'auto',
              fontSize: '0.78rem',
              color: 'var(--text-primary)',
            }}
          >
            {JSON.stringify(selectedReport, null, 2)}
          </pre>
        )}
      </Modal>
    </div>
  );
};

export default ReportsPage;

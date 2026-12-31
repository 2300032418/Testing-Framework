import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  History,
  Filter,
  ChevronLeft,
  ChevronRight,
  BarChart2,
  RotateCcw,
  Calendar,
} from 'lucide-react';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import { getApplications, getExecutions, extractApiError } from '../../services/api';

const PAGE_SIZE = 10;

const ExecutionHistoryPage = () => {
  const navigate = useNavigate();
  const [apps, setApps] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);

  const [filterApp, setFilterApp] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [filterSource, setFilterSource] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const loadApps = async () => {
      try {
        const res = await getApplications();
        setApps(Array.isArray(res.data) ? res.data : []);
      } catch (err) {
        setError(extractApiError(err, 'Failed to load applications list.'));
      }
    };
    loadApps();
  }, []);

  const fetchHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {
        page,
        page_size: PAGE_SIZE,
      };
      if (filterApp) params.application = filterApp;
      if (filterStatus) params.status = filterStatus;
      if (filterSource) params.source = filterSource;

      const res = await getExecutions(params);
      setExecutions(Array.isArray(res.data) ? res.data : []);
      setTotalCount(res.count || 0);
      setHasNext(Boolean(res.next));
      setHasPrev(Boolean(res.previous));
    } catch (err) {
      setError(extractApiError(err, 'Failed to fetch execution history.'));
    } finally {
      setLoading(false);
    }
  }, [page, filterApp, filterStatus, filterSource]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const handleResetFilters = () => {
    setFilterApp('');
    setFilterStatus('');
    setFilterSource('');
    setPage(1);
  };

  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <History size={26} color="var(--accent-primary)" />
            Execution History
          </h1>
          <p className="page-subtitle">
            Newest-first audit log of MANUAL_UI and JENKINS_CI performance test runs with server-side filtering and pagination.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-primary" onClick={() => navigate('/execution')}>
            Run New Test
          </button>
        </div>
      </div>

      <AlertBanner type="danger" message={error} onDismiss={() => setError(null)} />

      {/* Filter Toolbar */}
      <div
        className="card"
        style={{
          padding: '1rem 1.25rem',
          marginBottom: '1.5rem',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
          gap: '1rem',
          alignItems: 'end',
        }}
      >
        <div>
          <label className="form-label" style={{ fontSize: '0.78rem' }}>
            <Filter size={12} style={{ display: 'inline', marginRight: 4 }} />
            Application
          </label>
          <select
            className="form-select"
            value={filterApp}
            onChange={(e) => {
              setFilterApp(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Applications</option>
            {apps.map((app) => (
              <option key={app.id} value={app.id}>{app.name}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="form-label" style={{ fontSize: '0.78rem' }}>Execution Status</label>
          <select
            className="form-select"
            value={filterStatus}
            onChange={(e) => {
              setFilterStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Statuses</option>
            <option value="COMPLETED">COMPLETED</option>
            <option value="RUNNING">RUNNING</option>
            <option value="PENDING">PENDING</option>
            <option value="FAILED">FAILED</option>
          </select>
        </div>

        <div>
          <label className="form-label" style={{ fontSize: '0.78rem' }}>Execution Source</label>
          <select
            className="form-select"
            value={filterSource}
            onChange={(e) => {
              setFilterSource(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Sources</option>
            <option value="MANUAL_UI">MANUAL_UI</option>
            <option value="JENKINS_CI">JENKINS_CI</option>
          </select>
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
          <button className="btn btn-secondary" onClick={handleResetFilters}>
            <RotateCcw size={14} />
            Reset Filters
          </button>
        </div>
      </div>

      {/* Table */}
      {loading ? (
        <LoadingSpinner message="Loading execution history..." />
      ) : executions.length === 0 ? (
        <EmptyState
          title="No executions match the selected filters"
          description="Try clearing filters or execute a new performance test."
          actionText="Clear Filters"
          onAction={handleResetFilters}
        />
      ) : (
        <div className="card">
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Execution ID</th>
                  <th>Application</th>
                  <th>Date & Time</th>
                  <th>Source</th>
                  <th>Execution Status</th>
                  <th>Performance Status</th>
                  <th>Avg Latency</th>
                  <th>P95 Latency</th>
                  <th>Throughput</th>
                  <th>Error Rate</th>
                  <th style={{ textAlign: 'right' }}>Details</th>
                </tr>
              </thead>
              <tbody>
                {executions.map((exec) => {
                  const res = exec.result || {};
                  const overall = res.analysis?.overallStatus;
                  const timestamp = exec.startedAt || exec.createdAt || exec.created_at;

                  return (
                    <tr key={exec.id}>
                      <td>
                        <code style={{ fontWeight: 700, color: 'var(--accent-primary)', fontSize: '0.8rem' }}>
                          {exec.runId || `exec-${exec.id}`}
                        </code>
                      </td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{exec.appName}</div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{exec.testName}</div>
                      </td>
                      <td style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                          <Calendar size={12} />
                          {timestamp ? new Date(timestamp).toLocaleString() : '-'}
                        </div>
                      </td>
                      <td>
                        <span className={`badge ${exec.executionSource === 'JENKINS_CI' ? 'badge-info' : 'badge-neutral'}`}>
                          {exec.executionSource || 'MANUAL_UI'}
                        </span>
                      </td>
                      <td>
                        <StatusBadge status={exec.status} />
                      </td>
                      <td>
                        {overall ? <StatusBadge status={overall} /> : <span style={{ color: 'var(--text-muted)' }}>-</span>}
                      </td>
                      <td className="mono">{res.avgResponseTime !== undefined ? `${res.avgResponseTime} ms` : '-'}</td>
                      <td className="mono">{res.p95 !== undefined ? `${res.p95} ms` : '-'}</td>
                      <td className="mono">{res.throughput !== undefined ? `${res.throughput} req/s` : '-'}</td>
                      <td className="mono">{res.errorRate !== undefined ? `${res.errorRate}%` : '-'}</td>
                      <td style={{ textAlign: 'right' }}>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => navigate(`/results/${exec.id}`)}
                        >
                          <BarChart2 size={13} />
                          Open
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination Controls */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginTop: '1rem',
              paddingTop: '0.85rem',
              borderTop: '1px solid var(--border-color)',
              flexWrap: 'wrap',
              gap: '0.75rem',
              fontSize: '0.85rem',
              color: 'var(--text-secondary)',
            }}
          >
            <div>
              Showing page <strong>{page}</strong> of <strong>{totalPages}</strong> ({totalCount} total execution{totalCount === 1 ? '' : 's'})
            </div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                className="btn btn-secondary btn-sm"
                disabled={!hasPrev || page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft size={14} />
                Previous
              </button>
              <button
                className="btn btn-secondary btn-sm"
                disabled={!hasNext}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ExecutionHistoryPage;

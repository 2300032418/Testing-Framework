import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Layers,
  Plus,
  Search,
  ExternalLink,
  Edit2,
  Trash2,
  Globe,
  Calendar,
  Eye,
  Sliders,
} from 'lucide-react';
import Modal from '../../components/common/Modal';
import StatusBadge from '../../components/common/StatusBadge';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import EmptyState from '../../components/common/EmptyState';
import AlertBanner from '../../components/common/AlertBanner';
import {
  getApplications,
  getApplicationDetail,
  createApplication,
  updateApplication,
  deleteApplication,
  extractApiError,
} from '../../services/api';

const ApplicationsPage = () => {
  const navigate = useNavigate();
  const [apps, setApps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [alert, setAlert] = useState(null);

  // Modal states
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isViewModalOpen, setIsViewModalOpen] = useState(false);
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [selectedApp, setSelectedApp] = useState(null);

  // Form states
  const [formData, setFormData] = useState({
    name: '',
    targetUrl: '',
    description: '',
    status: 'Active',
  });
  const [formError, setFormError] = useState('');

  const fetchApps = async () => {
    setLoading(true);
    try {
      const res = await getApplications();
      const list = Array.isArray(res.data) ? res.data : (res.data?.results || []);
      setApps(list);
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to retrieve applications.') });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchApps();
  }, []);

  const handleOpenAdd = () => {
    setFormData({ name: '', targetUrl: '', description: '', status: 'Active' });
    setFormError('');
    setIsAddModalOpen(true);
  };

  const handleOpenEdit = (app) => {
    setSelectedApp(app);
    setFormData({
      name: app.name,
      targetUrl: app.targetUrl,
      description: app.description || '',
      status: app.status || 'Active',
    });
    setFormError('');
    setIsEditModalOpen(true);
  };

  const handleOpenView = async (app) => {
    setSelectedApp(app);
    setIsViewModalOpen(true);
    try {
      const res = await getApplicationDetail(app.id);
      if (res.data) {
        setSelectedApp(res.data);
      }
    } catch (err) {
      setAlert({ type: 'danger', message: extractApiError(err, 'Failed to load application details.') });
    }
  };

  const handleOpenDelete = (app) => {
    setSelectedApp(app);
    setIsDeleteModalOpen(true);
  };

  const validateForm = () => {
    if (!formData.name.trim()) return 'Application name is required.';
    if (!formData.targetUrl.trim()) return 'Target URL endpoint is required.';
    try {
      const parsed = new URL(formData.targetUrl.trim());
      if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
        return 'Target URL must start with http:// or https://';
      }
    } catch (_) {
      return 'Please enter a valid URL (e.g., http://127.0.0.1:8000/api/sample-target/).';
    }
    return '';
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    const errorMsg = validateForm();
    if (errorMsg) {
      setFormError(errorMsg);
      return;
    }

    setSubmitting(true);
    try {
      await createApplication({
        name: formData.name.trim(),
        targetUrl: formData.targetUrl.trim(),
        description: formData.description.trim(),
        status: formData.status,
      });
      setIsAddModalOpen(false);
      setAlert({ type: 'success', message: `Application "${formData.name}" successfully registered.` });
      fetchApps();
    } catch (err) {
      setFormError(extractApiError(err, 'Failed to register application.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleUpdate = async (e) => {
    e.preventDefault();
    const errorMsg = validateForm();
    if (errorMsg) {
      setFormError(errorMsg);
      return;
    }

    setSubmitting(true);
    try {
      await updateApplication(selectedApp.id, {
        name: formData.name.trim(),
        targetUrl: formData.targetUrl.trim(),
        description: formData.description.trim(),
        status: formData.status,
      });
      setIsEditModalOpen(false);
      setAlert({ type: 'success', message: `Application "${formData.name}" updated successfully.` });
      fetchApps();
    } catch (err) {
      setFormError(extractApiError(err, 'Failed to update application details.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    setSubmitting(true);
    try {
      await deleteApplication(selectedApp.id);
      setIsDeleteModalOpen(false);
      setAlert({ type: 'warning', message: `Application "${selectedApp.name}" was deleted.` });
      fetchApps();
    } catch (err) {
      setIsDeleteModalOpen(false);
      setAlert({
        type: 'danger',
        message: extractApiError(err, 'Failed to delete application. Ensure no executions are currently RUNNING.'),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const filteredApps = apps.filter(
    (app) =>
      (app.name || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (app.targetUrl || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (app.description || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            <Layers size={26} color="var(--accent-primary)" />
            Target Applications
          </h1>
          <p className="page-subtitle">
            Register, inspect, edit, and manage target web applications and APIs for automated performance testing.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-primary" onClick={handleOpenAdd}>
            <Plus size={16} />
            Register Application
          </button>
        </div>
      </div>

      <AlertBanner
        type={alert?.type}
        message={alert?.message}
        onDismiss={() => setAlert(null)}
      />

      {/* Filter and Search Bar */}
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
        <div style={{ position: 'relative', flex: 1, minWidth: 260, maxWidth: 440 }}>
          <input
            type="text"
            className="form-input"
            style={{ paddingLeft: '2.5rem' }}
            placeholder="Search by application name, target URL, or description..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <Search
            size={16}
            style={{
              position: 'absolute',
              left: '0.85rem',
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--text-muted)',
            }}
          />
        </div>
        <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
          Showing <strong>{filteredApps.length}</strong> of <strong>{apps.length}</strong> services
        </div>
      </div>

      {/* Applications List */}
      {loading ? (
        <LoadingSpinner message="Fetching registered applications..." />
      ) : filteredApps.length === 0 ? (
        <EmptyState
          title={searchQuery ? 'No matching applications found' : 'No applications registered yet'}
          description={
            searchQuery
              ? 'Try adjusting your search criteria.'
              : 'Add your target API or web application to begin configuring JMeter load scenarios.'
          }
          actionText={searchQuery ? undefined : 'Register First Application'}
          onAction={handleOpenAdd}
        />
      ) : (
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Application Name</th>
                <th>Target URL</th>
                <th>Description</th>
                <th>Status</th>
                <th>Registered Date</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredApps.map((app) => (
                <tr key={app.id}>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                      <div
                        style={{
                          width: 32,
                          height: 32,
                          borderRadius: 6,
                          backgroundColor: 'rgba(6, 182, 212, 0.12)',
                          color: 'var(--accent-primary)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          flexShrink: 0,
                        }}
                      >
                        <Globe size={16} />
                      </div>
                      <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                        {app.name}
                      </span>
                    </div>
                  </td>
                  <td>
                    <a
                      href={app.targetUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.35rem',
                        color: 'var(--accent-primary)',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.82rem',
                      }}
                    >
                      {app.targetUrl}
                      <ExternalLink size={12} />
                    </a>
                  </td>
                  <td style={{ maxWidth: 300, color: 'var(--text-secondary)' }}>
                    {app.description || '-'}
                  </td>
                  <td>
                    <StatusBadge status={app.status || 'Active'} />
                  </td>
                  <td style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <Calendar size={13} />
                      {app.createdAt ? new Date(app.createdAt).toLocaleDateString() : '-'}
                    </div>
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    <div style={{ display: 'inline-flex', gap: '0.4rem' }}>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleOpenView(app)}
                        title="View Application Details"
                      >
                        <Eye size={13} />
                        View
                      </button>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleOpenEdit(app)}
                        title="Edit Application"
                      >
                        <Edit2 size={13} />
                        Edit
                      </button>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={() => handleOpenDelete(app)}
                        title="Delete Application"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* View Application Details Modal */}
      <Modal
        isOpen={isViewModalOpen}
        onClose={() => setIsViewModalOpen(false)}
        title={`Application Details: ${selectedApp?.name || ''}`}
        footer={
          <>
            <button
              className="btn btn-secondary"
              onClick={() => {
                setIsViewModalOpen(false);
                navigate('/tests/create');
              }}
            >
              <Sliders size={14} />
              Configure Test
            </button>
            <button className="btn btn-primary" onClick={() => setIsViewModalOpen(false)}>
              Close
            </button>
          </>
        }
      >
        {selectedApp && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.75rem', background: 'var(--bg-surface)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
              <div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Application ID</div>
                <div className="mono" style={{ fontWeight: 700 }}>#{selectedApp.id}</div>
              </div>
              <StatusBadge status={selectedApp.status || 'Active'} />
            </div>

            <div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.2rem' }}>Name</div>
              <div style={{ fontWeight: 600 }}>{selectedApp.name}</div>
            </div>

            <div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.2rem' }}>Target URL</div>
              <div className="mono" style={{ fontSize: '0.85rem', color: 'var(--accent-primary)', wordBreak: 'break-all' }}>
                {selectedApp.targetUrl}
              </div>
            </div>

            <div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.2rem' }}>Description</div>
              <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
                {selectedApp.description || 'No description provided.'}
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', paddingTop: '0.5rem', borderTop: '1px solid var(--border-color)', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              <div>
                <strong>Created:</strong> {selectedApp.createdAt ? new Date(selectedApp.createdAt).toLocaleString() : '-'}
              </div>
              <div>
                <strong>Updated:</strong> {selectedApp.updatedAt ? new Date(selectedApp.updatedAt).toLocaleString() : '-'}
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Add Application Modal */}
      <Modal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        title="Register New Application"
        footer={
          <>
            <button className="btn btn-secondary" onClick={() => setIsAddModalOpen(false)} disabled={submitting}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={handleCreate} disabled={submitting}>
              {submitting ? 'Registering...' : 'Register Service'}
            </button>
          </>
        }
      >
        <form onSubmit={handleCreate}>
          {formError && (
            <div className="form-error" style={{ marginBottom: '1rem', padding: '0.6rem', background: 'var(--status-danger-bg)', borderRadius: 4 }}>
              {formError}
            </div>
          )}
          <div className="form-group">
            <label className="form-label">
              Application Name <span className="required">*</span>
            </label>
            <input
              type="text"
              className="form-input"
              placeholder="e.g., Sample Target Microservice"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">
              Target URL <span className="required">*</span>
            </label>
            <input
              type="url"
              className="form-input"
              placeholder="http://127.0.0.1:8000/api/sample-target/"
              value={formData.targetUrl}
              onChange={(e) => setFormData({ ...formData, targetUrl: e.target.value })}
            />
            <div className="form-helper">
              Must include http:// or https:// protocol and valid hostname.
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Service Description</label>
            <textarea
              className="form-textarea"
              rows={3}
              placeholder="Brief description of workloads, traffic patterns, and dependencies..."
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            />
          </div>
        </form>
      </Modal>

      {/* Edit Application Modal */}
      <Modal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        title={`Edit Application: ${selectedApp?.name || ''}`}
        footer={
          <>
            <button className="btn btn-secondary" onClick={() => setIsEditModalOpen(false)} disabled={submitting}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={handleUpdate} disabled={submitting}>
              {submitting ? 'Saving...' : 'Save Changes'}
            </button>
          </>
        }
      >
        <form onSubmit={handleUpdate}>
          {formError && (
            <div className="form-error" style={{ marginBottom: '1rem', padding: '0.6rem', background: 'var(--status-danger-bg)', borderRadius: 4 }}>
              {formError}
            </div>
          )}
          <div className="form-group">
            <label className="form-label">
              Application Name <span className="required">*</span>
            </label>
            <input
              type="text"
              className="form-input"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">
              Target URL <span className="required">*</span>
            </label>
            <input
              type="url"
              className="form-input"
              value={formData.targetUrl}
              onChange={(e) => setFormData({ ...formData, targetUrl: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Status</label>
            <select
              className="form-select"
              value={formData.status}
              onChange={(e) => setFormData({ ...formData, status: e.target.value })}
            >
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Service Description</label>
            <textarea
              className="form-textarea"
              rows={3}
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            />
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={isDeleteModalOpen}
        onClose={() => setIsDeleteModalOpen(false)}
        title="Confirm Application Deletion"
        footer={
          <>
            <button className="btn btn-secondary" onClick={() => setIsDeleteModalOpen(false)} disabled={submitting}>
              Cancel
            </button>
            <button className="btn btn-danger" onClick={handleDelete} disabled={submitting}>
              {submitting ? 'Deleting...' : 'Delete Application'}
            </button>
          </>
        }
      >
        <p style={{ fontSize: '0.92rem', color: 'var(--text-secondary)' }}>
          Are you sure you want to delete <strong>{selectedApp?.name}</strong>?
        </p>
        <p style={{ fontSize: '0.85rem', color: 'var(--status-danger)', marginTop: '0.75rem' }}>
          Associated test configurations, execution records, and reports will be permanently removed. Deletion is blocked if any test execution is currently RUNNING.
        </p>
      </Modal>
    </div>
  );
};

export default ApplicationsPage;

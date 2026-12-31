import React, { useState, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Sun,
  Moon,
  Server,
  RefreshCw,
  Search,
  Plus,
  Terminal,
  ChevronRight,
  ShieldCheck,
} from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import { getHealthStatus } from '../../services/api';

const routeBreadcrumbMap = {
  '/': ['Monitor', 'Dashboard Overview'],
  '/applications': ['Configuration', 'Target Applications'],
  '/tests': ['Configuration', 'Test Configurations'],
  '/tests/create': ['Configuration', 'Test Configurations'],
  '/execution': ['Execution', 'Manual Test Runner'],
  '/history': ['Telemetry', 'Execution History'],
  '/results': ['Telemetry', 'Results, Analysis & Recommendations'],
  '/reports': ['Archive', 'Performance Reports & Exports'],
  '/jenkins': ['CI/CD', 'Jenkins Pipeline Runs'],
};

const Topbar = () => {
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const [backendHealth, setBackendHealth] = useState({ status: 'checking', isLive: false });
  const [checking, setChecking] = useState(false);

  const checkStatus = async () => {
    setChecking(true);
    const result = await getHealthStatus();
    setBackendHealth({
      status: result.isLive ? 'Online' : 'Offline',
      isLive: result.isLive,
      details: result.data,
    });
    setChecking(false);
  };

  useEffect(() => {
    checkStatus();
    const interval = setInterval(checkStatus, 30000);
    return () => clearInterval(interval);
  }, []);

  const breadcrumbs =
    routeBreadcrumbMap[location.pathname] ||
    (location.pathname.startsWith('/results')
      ? routeBreadcrumbMap['/results']
      : ['Overview', 'Console']);

  return (
    <header
      style={{
        height: 'var(--topbar-height)',
        backgroundColor: 'var(--bg-glass)',
        backdropFilter: 'blur(12px)',
        borderBottom: '1px solid var(--border-color)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 2.25rem',
        position: 'sticky',
        top: 0,
        zIndex: 40,
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      {/* Breadcrumb Navigation */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', fontSize: '0.86rem' }}>
        <span style={{ fontWeight: 700, color: 'var(--text-muted)' }}>PerfEngine</span>
        <ChevronRight size={14} color="var(--border-color)" />
        <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>{breadcrumbs[0]}</span>
        <ChevronRight size={14} color="var(--border-color)" />
        <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>{breadcrumbs[1]}</span>
      </div>

      {/* Topbar Actions & Live Monitoring */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        {/* Quick Search Shortcut Pill */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            padding: '0.35rem 0.75rem',
            borderRadius: 'var(--radius-sm)',
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-color)',
            fontSize: '0.78rem',
            color: 'var(--text-muted)',
            cursor: 'pointer',
          }}
          onClick={() => navigate('/applications')}
          title="Search applications or test plans"
        >
          <Search size={13} />
          <span>Quick Search...</span>
          <span
            style={{
              padding: '0.1rem 0.4rem',
              borderRadius: 4,
              backgroundColor: 'var(--bg-tertiary)',
              border: '1px solid var(--border-color)',
              fontSize: '0.68rem',
              fontWeight: 700,
            }}
          >
            Ctrl K
          </span>
        </div>

        {/* Backend API Connectivity Pill */}
        <div
          title={
            backendHealth.isLive
              ? 'Django REST Framework backend operational at http://localhost:8000'
              : 'Backend unreachable. Local workspace seed store active.'
          }
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            padding: '0.35rem 0.85rem',
            borderRadius: 9999,
            fontSize: '0.76rem',
            fontWeight: 700,
            backgroundColor: backendHealth.isLive ? 'var(--status-success-bg)' : 'var(--status-warning-bg)',
            color: backendHealth.isLive ? 'var(--status-success)' : 'var(--status-warning)',
            border: `1px solid ${backendHealth.isLive ? 'rgba(16, 185, 129, 0.3)' : 'rgba(245, 158, 11, 0.3)'}`,
            boxShadow: backendHealth.isLive ? '0 0 10px rgba(16, 185, 129, 0.15)' : 'none',
          }}
        >
          <span
            className="pulse-dot"
            style={{
              width: 7,
              height: 7,
              borderRadius: '50%',
              backgroundColor: backendHealth.isLive ? 'var(--status-success)' : 'var(--status-warning)',
            }}
          />
          <span>API: {backendHealth.status}</span>
          <button
            onClick={checkStatus}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'inherit',
              cursor: 'pointer',
              padding: 0,
              display: 'flex',
            }}
            title="Refresh backend status"
          >
            <RefreshCw size={11} className={checking ? 'animate-spin' : ''} />
          </button>
        </div>

        {/* Quick Launch Test Action */}
        <button
          className="btn btn-primary btn-sm"
          onClick={() => navigate('/tests/create')}
          style={{ padding: '0.38rem 0.85rem' }}
        >
          <Plus size={14} />
          New Test
        </button>

        {/* Theme Toggle Button */}
        <button
          onClick={toggleTheme}
          title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Theme`}
          style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border-color)',
            color: 'var(--text-primary)',
            borderRadius: 'var(--radius-sm)',
            cursor: 'pointer',
            padding: '0.45rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transition: 'all var(--transition-fast)',
          }}
        >
          {theme === 'dark' ? <Sun size={16} color="#38bdf8" /> : <Moon size={16} color="#6366f1" />}
        </button>
      </div>
    </header>
  );
};

export default Topbar;

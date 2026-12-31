import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Layers,
  FilePlus2,
  PlaySquare,
  BarChart2,
  FileText,
  History,
  GitBranch,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Activity,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

const navigationGroups = [
  {
    category: 'Overview',
    items: [
      { path: '/', label: 'Dashboard', icon: LayoutDashboard },
    ],
  },
  {
    category: 'Test Configuration',
    items: [
      { path: '/applications', label: 'Applications', icon: Layers },
      { path: '/tests/create', label: 'Test Configurations', icon: FilePlus2 },
    ],
  },
  {
    category: 'Execution & Telemetry',
    items: [
      { path: '/execution', label: 'Test Execution', icon: PlaySquare },
      { path: '/history', label: 'Execution History', icon: History },
      { path: '/results', label: 'Results & Analysis', icon: BarChart2 },
      { path: '/reports', label: 'Reports & Exports', icon: FileText },
      { path: '/jenkins', label: 'Jenkins CI Runs', icon: GitBranch },
    ],
  },
];

const Sidebar = ({ isCollapsed, toggleSidebar }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <aside
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        bottom: 0,
        width: isCollapsed ? 'var(--sidebar-collapsed-width)' : 'var(--sidebar-width)',
        backgroundColor: 'var(--bg-secondary)',
        borderRight: '1px solid var(--border-color)',
        display: 'flex',
        flexDirection: 'column',
        zIndex: 50,
        transition: 'width var(--transition-normal)',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      {/* Brand Header */}
      <div
        style={{
          height: 'var(--topbar-height)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: isCollapsed ? 'center' : 'space-between',
          padding: isCollapsed ? '0' : '0 1.25rem',
          borderBottom: '1px solid var(--border-color)',
          backgroundColor: 'var(--bg-surface)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', overflow: 'hidden' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 8,
              background: 'var(--accent-gradient)',
              color: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              boxShadow: '0 2px 8px rgba(6, 182, 212, 0.4)',
            }}
          >
            <Activity size={20} />
          </div>
          {!isCollapsed && (
            <div style={{ display: 'flex', flexDirection: 'column', whiteSpace: 'nowrap' }}>
              <span style={{ fontWeight: 800, fontSize: '0.98rem', color: 'var(--text-primary)', letterSpacing: '-0.02em' }}>
                PerfEngine
              </span>
              <span style={{ fontSize: '0.7rem', color: 'var(--accent-primary)', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--status-success)', display: 'inline-block' }} />
                JMeter Core v5.6
              </span>
            </div>
          )}
        </div>

        {!isCollapsed && (
          <button
            onClick={toggleSidebar}
            title="Collapse Sidebar"
            style={{
              background: 'var(--bg-tertiary)',
              border: '1px solid var(--border-color)',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              padding: '0.3rem',
              borderRadius: 6,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <ChevronLeft size={16} />
          </button>
        )}
      </div>

      {/* Navigation Groups */}
      <nav style={{ flex: 1, padding: '1.25rem 0.75rem', display: 'flex', flexDirection: 'column', gap: '1.25rem', overflowY: 'auto' }}>
        {navigationGroups.map((group) => (
          <div key={group.category}>
            {!isCollapsed && (
              <div
                style={{
                  fontSize: '0.7rem',
                  fontWeight: 700,
                  textTransform: 'uppercase',
                  letterSpacing: '0.08em',
                  color: 'var(--text-muted)',
                  padding: '0 0.65rem 0.45rem 0.65rem',
                }}
              >
                {group.category}
              </div>
            )}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    end={item.path === '/'}
                    style={({ isActive }) => ({
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.85rem',
                      padding: '0.62rem 0.85rem',
                      borderRadius: 'var(--radius-sm)',
                      fontSize: '0.86rem',
                      fontWeight: isActive ? 700 : 500,
                      color: isActive ? '#ffffff' : 'var(--text-secondary)',
                      background: isActive
                        ? 'linear-gradient(90deg, rgba(6, 182, 212, 0.22) 0%, rgba(59, 130, 246, 0.12) 100%)'
                        : 'transparent',
                      border: isActive
                        ? '1px solid rgba(6, 182, 212, 0.4)'
                        : '1px solid transparent',
                      boxShadow: isActive ? '0 2px 10px rgba(6, 182, 212, 0.15)' : 'none',
                      transition: 'all var(--transition-fast)',
                      justifyContent: isCollapsed ? 'center' : 'flex-start',
                      whiteSpace: 'nowrap',
                      position: 'relative',
                    })}
                    title={isCollapsed ? item.label : undefined}
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <div
                            style={{
                              position: 'absolute',
                              left: 0,
                              top: '20%',
                              bottom: '20%',
                              width: 3,
                              borderRadius: '0 4px 4px 0',
                              background: 'var(--accent-primary)',
                              boxShadow: '0 0 8px var(--accent-primary)',
                            }}
                          />
                        )}
                        <Icon size={18} style={{ flexShrink: 0, color: isActive ? 'var(--accent-primary)' : 'inherit' }} />
                        {!isCollapsed && <span>{item.label}</span>}
                      </>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Expand button when collapsed */}
      {isCollapsed && (
        <div style={{ display: 'flex', justifyContent: 'center', padding: '0.75rem' }}>
          <button
            onClick={toggleSidebar}
            title="Expand Sidebar"
            style={{
              background: 'var(--bg-tertiary)',
              border: '1px solid var(--border-color)',
              color: 'var(--text-muted)',
              borderRadius: 6,
              cursor: 'pointer',
              padding: 6,
            }}
          >
            <ChevronRight size={18} />
          </button>
        </div>
      )}

      {/* User Footer Profile */}
      <div
        style={{
          padding: '1rem 0.95rem',
          borderTop: '1px solid var(--border-color)',
          backgroundColor: 'var(--bg-surface)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: isCollapsed ? 'center' : 'space-between',
          gap: '0.5rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', overflow: 'hidden' }}>
          <div
            style={{
              width: 34,
              height: 34,
              borderRadius: '50%',
              background: 'linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%)',
              color: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 800,
              fontSize: '0.88rem',
              flexShrink: 0,
              boxShadow: '0 2px 6px rgba(0, 0, 0, 0.4)',
            }}
          >
            {user?.name ? user.name.charAt(0).toUpperCase() : 'D'}
          </div>
          {!isCollapsed && (
            <div style={{ overflow: 'hidden', whiteSpace: 'nowrap' }}>
              <div style={{ fontSize: '0.86rem', fontWeight: 700, color: 'var(--text-primary)', textOverflow: 'ellipsis', overflow: 'hidden' }}>
                {user?.name || 'DevOps Engineer'}
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                {user?.role || 'Lead QA & SRE'}
              </div>
            </div>
          )}
        </div>

        {!isCollapsed && (
          <button
            onClick={handleLogout}
            title="Logout"
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--status-danger)',
              cursor: 'pointer',
              padding: 6,
              borderRadius: 4,
            }}
          >
            <LogOut size={16} />
          </button>
        )}
      </div>
    </aside>
  );
};

export default Sidebar;

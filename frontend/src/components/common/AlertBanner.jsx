import React from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

const AlertBanner = ({ type = 'info', message, onDismiss }) => {
  if (!message) return null;

  const config = {
    info: { icon: Info, color: 'var(--status-info)', bg: 'var(--status-info-bg)' },
    success: { icon: CheckCircle2, color: 'var(--status-success)', bg: 'var(--status-success-bg)' },
    warning: { icon: AlertCircle, color: 'var(--status-warning)', bg: 'var(--status-warning-bg)' },
    danger: { icon: AlertCircle, color: 'var(--status-danger)', bg: 'var(--status-danger-bg)' },
  }[type] || { icon: Info, color: 'var(--status-info)', bg: 'var(--status-info-bg)' };

  const Icon = config.icon;

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0.75rem 1rem',
        backgroundColor: config.bg,
        border: `1px solid ${config.color}33`,
        borderRadius: 'var(--radius-sm)',
        marginBottom: '1.25rem',
        color: config.color,
        fontSize: '0.875rem',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
        <Icon size={18} />
        <span style={{ color: 'var(--text-primary)' }}>{message}</span>
      </div>
      {onDismiss && (
        <button
          onClick={onDismiss}
          style={{
            background: 'transparent',
            border: 'none',
            color: 'inherit',
            cursor: 'pointer',
            padding: 2,
            display: 'flex',
          }}
        >
          <X size={16} />
        </button>
      )}
    </div>
  );
};

export default AlertBanner;

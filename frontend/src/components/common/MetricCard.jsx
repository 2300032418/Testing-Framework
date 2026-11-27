import React from 'react';
import { TrendingUp, TrendingDown } from 'lucide-react';

const MetricCard = ({ label, value, subtext, icon: Icon, color = '#06b6d4', trend, deltaText }) => {
  return (
    <div className="metric-card">
      <div className="metric-card-top">
        <span className="metric-label">{label}</span>
        {Icon && (
          <div
            className="metric-icon-wrap"
            style={{
              backgroundColor: `${color}18`,
              color: color,
              border: `1px solid ${color}33`,
              boxShadow: `0 2px 8px ${color}22`,
            }}
          >
            <Icon size={19} />
          </div>
        )}
      </div>

      <div className="metric-value">{value}</div>

      <div className="metric-sub">
        {trend !== undefined && (
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.2rem',
              padding: '0.12rem 0.45rem',
              borderRadius: 4,
              fontSize: '0.72rem',
              fontWeight: 700,
              backgroundColor: trend >= 0 ? 'var(--status-success-bg)' : 'var(--status-danger-bg)',
              color: trend >= 0 ? 'var(--status-success)' : 'var(--status-danger)',
              border: `1px solid ${trend >= 0 ? 'rgba(16, 185, 129, 0.3)' : 'rgba(244, 63, 94, 0.3)'}`,
            }}
          >
            {trend >= 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
            {deltaText || (trend >= 0 ? `+${trend}%` : `${trend}%`)}
          </span>
        )}
        <span>{subtext}</span>
      </div>
    </div>
  );
};

export default MetricCard;

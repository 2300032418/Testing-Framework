import React from 'react';
import { CheckCircle2, XCircle, AlertCircle, PlayCircle, Clock } from 'lucide-react';

const StatusBadge = ({ status }) => {
  const norm = (status || '').toLowerCase();

  switch (norm) {
    case 'completed':
    case 'active':
    case 'healthy':
    case 'passed':
      return (
        <span className="badge badge-success">
          <span
            style={{
              width: 6,
              height: 6,
              borderRadius: '50%',
              backgroundColor: 'currentColor',
              display: 'inline-block',
            }}
          />
          {status}
        </span>
      );
    case 'running':
    case 'in-progress':
      return (
        <span className="badge badge-info">
          <PlayCircle size={12} className="animate-spin" />
          {status}
        </span>
      );
    case 'failed':
    case 'error':
    case 'critical':
      return (
        <span className="badge badge-danger">
          <XCircle size={12} />
          {status}
        </span>
      );
    case 'warning':
    case 'degraded':
      return (
        <span className="badge badge-warning">
          <AlertCircle size={12} />
          {status}
        </span>
      );
    default:
      return (
        <span className="badge badge-neutral">
          <Clock size={12} />
          {status || 'Unknown'}
        </span>
      );
  }
};

export default StatusBadge;

import React from 'react';

interface SeverityBadgeProps {
  severity: string;
}

export const SeverityBadge: React.FC<SeverityBadgeProps> = ({ severity }) => (
  <span className={`badge badge-${severity.toLowerCase()}`}>{severity}</span>
);

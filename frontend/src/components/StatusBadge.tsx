import React from 'react';

interface StatusBadgeProps {
  status: string;
  size?: 'sm' | 'md';
}

const STYLE_MAP: Record<string, string> = {
  normal: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  online: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  active: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  open: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  running: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  confirmed: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  resolved: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',
  scheduled: 'bg-[#DCFCE7] text-[#15803D] border-[#BBF7D0]',

  attention: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  warning: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  partial: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  under_review: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  pending: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  in_progress: 'bg-[#DBEAFE] text-[#1D4ED8] border-[#BFDBFE]',
  acknowledged: 'bg-[#DBEAFE] text-[#1D4ED8] border-[#BFDBFE]',
  sent: 'bg-[#DBEAFE] text-[#1D4ED8] border-[#BFDBFE]',

  fault: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  critical: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  high: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  closed: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  failed: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  timed_out: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  rejected: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',

  disconnected: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
  unknown: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
  unconfigured: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
  inactive: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
  stopped: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
  cancelled: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, size = 'sm' }) => {
  const norm = (status || 'unknown').toLowerCase();
  const cls = STYLE_MAP[norm] || 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]';
  const label = norm.replace(/_/g, ' ').toUpperCase();
  return (
    <span
      className={`inline-flex items-center font-semibold border rounded ${
        size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs'
      } ${cls}`}
    >
      {label}
    </span>
  );
};

import React from 'react';
import { AlertCircle, Info, ShieldAlert, WifiOff } from 'lucide-react';

interface StateBannerProps {
  variant: 'empty' | 'disconnected' | 'error' | 'permission_denied';
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const StateBanner: React.FC<StateBannerProps> = ({ variant, title, description, action }) => {
  const styles = {
    empty: 'bg-white border-[#DCE4EE] text-[#0F2942]',
    disconnected: 'bg-[#F8FAFC] border-[#CBD5E1] text-[#334155]',
    error: 'bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]',
    permission_denied: 'bg-[#FFFBEB] border-[#FDE68A] text-[#92400E]',
  }[variant];

  const Icon =
    variant === 'disconnected'
      ? WifiOff
      : variant === 'error'
      ? AlertCircle
      : variant === 'permission_denied'
      ? ShieldAlert
      : Info;

  return (
    <div className={`border rounded-lg p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 ${styles}`}>
      <div className="flex items-start gap-3">
        <Icon className="w-5 h-5 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="text-xs mt-0.5 opacity-90">{description}</p>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
};

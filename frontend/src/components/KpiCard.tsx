import React from 'react';

interface KpiCardProps {
  icon: React.ReactNode;
  label: string;
  value: string;
  sublabel?: string;
  progressPct?: number | null;
}

export const KpiCard: React.FC<KpiCardProps> = ({
  icon,
  label,
  value,
  sublabel,
  progressPct,
}) => {
  return (
    <div className="neer-card px-4 py-3 flex items-center gap-3.5 min-w-0">
      <div className="w-10 h-10 rounded-lg bg-[#EFF5FB] text-[#1E4D7B] flex items-center justify-center shrink-0">
        {icon}
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-xs font-medium text-[#5B6F84] truncate">{label}</p>
        <p className="text-lg font-bold text-[#0F2942] leading-tight mt-0.5 truncate">{value}</p>
        {typeof progressPct === 'number' && (
          <div className="w-full h-1.5 bg-[#E6EDF5] rounded-full overflow-hidden mt-1.5">
            <div
              className="h-full bg-[#0F8A9C] rounded-full transition-all"
              style={{ width: `${Math.max(0, Math.min(100, progressPct))}%` }}
            />
          </div>
        )}
        {sublabel && <p className="text-[11px] text-[#5B6F84] mt-0.5 truncate">{sublabel}</p>}
      </div>
    </div>
  );
};

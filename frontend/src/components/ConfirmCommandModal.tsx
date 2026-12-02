import React from 'react';
import { AlertTriangle, CheckCircle2, ShieldAlert, X } from 'lucide-react';

interface ConfirmCommandModalProps {
  open: boolean;
  title: string;
  targetAsset: string;
  requestedAction: string;
  safetySummary?: Record<string, any>;
  warnings?: string[];
  submitting?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export const ConfirmCommandModal: React.FC<ConfirmCommandModalProps> = ({
  open,
  title,
  targetAsset,
  requestedAction,
  safetySummary,
  warnings = [],
  submitting = false,
  onCancel,
  onConfirm,
}) => {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[1200] flex items-center justify-center bg-[#0F2942]/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="bg-white border border-[#DCE4EE] rounded-lg shadow-2xl max-w-lg w-full overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#DCE4EE] flex items-center justify-between bg-[#F8FAFC]">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-[#1E4D7B]" />
            <h3 className="text-sm font-bold text-[#0F2942]">{title}</h3>
          </div>
          <button onClick={onCancel} className="text-[#5B6F84] hover:text-[#0F2942]" aria-label="Close confirmation dialog">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3 text-sm">
          <div className="bg-[#F8FAFC] border border-[#DCE4EE] rounded-md p-3 space-y-1.5">
            <div className="flex justify-between gap-2">
              <span className="text-xs text-[#5B6F84]">Target Asset</span>
              <span className="text-xs font-semibold text-[#0F2942]">{targetAsset}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-xs text-[#5B6F84]">Requested Action</span>
              <span className="text-xs font-semibold text-[#1E4D7B] uppercase">{requestedAction}</span>
            </div>
          </div>

          {safetySummary && (
            <div className="space-y-1">
              <p className="text-xs font-semibold text-[#0F2942]">Safety Interlock Verification</p>
              <div className="grid grid-cols-1 gap-1 text-xs">
                {Object.entries(safetySummary)
                  .filter(([, v]) => typeof v === 'boolean')
                  .map(([k, v]) => (
                    <div key={k} className="flex items-center gap-2">
                      <CheckCircle2 className={`w-3.5 h-3.5 ${v ? 'text-[#15803D]' : 'text-[#DC2626]'}`} />
                      <span className="capitalize">{k.replace(/_/g, ' ')}:</span>
                      <span className="font-medium">{v ? 'Verified' : 'Blocked'}</span>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {warnings.length > 0 && (
            <div className="bg-[#FFFBEB] border border-[#FDE68A] rounded p-3 space-y-1">
              {warnings.map((w, i) => (
                <div key={i} className="flex items-start gap-2 text-xs text-[#92400E]">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          <p className="text-xs text-[#5B6F84]">
            Operation will be transmitted to the field controller, logged in the audit trail, and confirmed upon hardware feedback.
          </p>
        </div>

        <div className="px-5 py-3 border-t border-[#DCE4EE] bg-[#F8FAFC] flex justify-end gap-2">
          <button onClick={onCancel} disabled={submitting} className="neer-btn-secondary">
            Cancel
          </button>
          <button onClick={onConfirm} disabled={submitting} className="neer-btn-primary">
            {submitting ? 'Executing...' : 'Confirm & Execute'}
          </button>
        </div>
      </div>
    </div>
  );
};

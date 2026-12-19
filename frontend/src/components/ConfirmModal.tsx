import { AlertTriangle } from 'lucide-react';

interface ConfirmModalProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmModal({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmModalProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#29231F]/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
    >
      <div className="editorial-card w-full max-w-md rounded-3xl p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#FDF0ED] text-[#A65D3F]">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <div>
            <h3 className="font-editorial text-2xl font-semibold text-[#29231F]">{title}</h3>
            <p className="mt-1.5 text-sm leading-relaxed text-[#81766D]">{description}</p>
          </div>
        </div>
        <div className="mt-6 flex justify-end gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            className="rounded-xl border border-[#D9B99B] bg-white px-4 py-2 text-sm font-medium text-[#29231F] transition hover:bg-[#FAF7F0]"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onConfirm}
            className="rounded-xl bg-[#A65D3F] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#8C4A30] disabled:opacity-60"
          >
            {busy ? 'Working...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

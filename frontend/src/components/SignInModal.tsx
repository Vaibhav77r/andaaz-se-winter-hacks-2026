import { ShieldCheck, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAppContext } from '../context/AppContext';

export function SignInModal() {
  const { signInModalOpen, setSignInModalOpen, workspaceUser, health } = useAppContext();

  if (!signInModalOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#29231F]/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
    >
      <div className="editorial-card w-full max-w-md rounded-3xl p-6">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h3 className="font-editorial text-2xl font-semibold text-[#29231F]">
                Workspace Access
              </h3>
              <p className="text-xs text-[#81766D]">{workspaceUser.label}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSignInModalOpen(false)}
            aria-label="Close workspace dialog"
            className="rounded-xl p-1.5 text-[#81766D] hover:bg-[#FAF7F0]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5 rounded-2xl border border-[#D9B99B] bg-[#FAF7F0] p-4">
          <p className="text-sm font-semibold text-[#29231F]">{workspaceUser.name}</p>
          <p className="mt-1 text-xs leading-relaxed text-[#81766D]">
            This MVP runs in honest single-user family archive mode. Multi-tenant authentication is
            intentionally omitted until Amazon Cognito is attached.
          </p>
          <div className="mt-3 flex items-center justify-between border-t border-[#D9B99B]/60 pt-3 text-xs">
            <span className="text-[#81766D]">Pipeline Mode</span>
            <span className="font-semibold text-[#A65D3F]">
              {health?.mode === 'live' ? 'LIVE AWS' : 'DEMO MODE'}
            </span>
          </div>
        </div>

        <div className="mt-5 flex justify-end gap-3">
          <button
            type="button"
            onClick={() => setSignInModalOpen(false)}
            className="rounded-xl border border-[#D9B99B] bg-white px-4 py-2 text-sm font-medium text-[#29231F]"
          >
            Close
          </button>
          <Link
            to="/dashboard"
            onClick={() => setSignInModalOpen(false)}
            className="rounded-xl bg-[#A65D3F] px-4 py-2 text-sm font-semibold text-white hover:bg-[#8C4A30]"
          >
            Open Family Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}

import { useState } from 'react';
import { Check, Copy, Link2, X } from 'lucide-react';

interface ShareModalProps {
  open: boolean;
  recipeTitle: string;
  shareUrl: string;
  onClose: () => void;
}

export function ShareModal({ open, recipeTitle, shareUrl, onClose }: ShareModalProps) {
  const [copied, setCopied] = useState(false);

  if (!open) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#29231F]/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
    >
      <div className="editorial-card w-full max-w-lg rounded-3xl p-6">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
              <Link2 className="h-5 w-5" />
            </div>
            <div>
              <h3 className="font-editorial text-2xl font-semibold text-[#29231F]">
                Share Heirloom Recipe
              </h3>
              <p className="text-xs text-[#81766D]">{recipeTitle}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close share dialog"
            className="rounded-xl p-1.5 text-[#81766D] hover:bg-[#FAF7F0] hover:text-[#29231F]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-4 text-sm text-[#81766D]">
          Anyone with this private unguessable token link can read the formatted recipe and family tips. Raw uploaded recordings remain private.
        </p>

        <div className="mt-4 flex items-center gap-2 rounded-2xl border border-[#D9B99B] bg-[#FAF7F0] p-2">
          <input
            type="text"
            readOnly
            value={shareUrl}
            aria-label="Share URL"
            className="w-full bg-transparent px-2 font-mono text-xs text-[#29231F] outline-none"
          />
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-[#A65D3F] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#8C4A30]"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy Link'}
          </button>
        </div>
      </div>
    </div>
  );
}

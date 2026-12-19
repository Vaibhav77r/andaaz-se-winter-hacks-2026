import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Edit3, ShieldCheck } from 'lucide-react';
import { getApiErrorMessage, verifyRecipeStatus } from '../api/client';
import { useToast } from '../context/ToastContext';

/**
 * @param {{
 *   recipe: any,
 *   cookingEvents?: any[],
 *   onVerified?: (result: any) => void,
 *   readOnly?: boolean,
 * }} props
 */
export function RecipeVerificationPanel({ recipe, cookingEvents = [], onVerified, readOnly = false }) {
  const { showToast } = useToast();
  const [busy, setBusy] = useState(false);

  const items = cookingEvents.length > 0 ? cookingEvents : recipe.steps || [];
  const explicitCount = items.filter(
    (item) => item.verification_status === 'explicit' || item.duration_status === 'explicitly_mentioned'
  ).length;
  const visualCount = items.filter(
    (item) =>
      item.verification_status === 'visually_observed' ||
      item.visibility === 'clearly_visible'
  ).length;
  const confirmCount = Math.max(0, items.length - explicitCount - visualCount);

  const handleVerify = async () => {
    setBusy(true);
    try {
      const res = await verifyRecipeStatus(recipe.id, {
        approved: true,
        mark_all_events_verified: true,
        verification_note: 'Verified through RecipeVerificationPanel.',
      });
      showToast('Recipe Verified & Approved', 'success', `${res.verified_events} event(s) marked confirmed.`);
      if (onVerified) onVerified(res);
    } catch (err) {
      showToast('Verification Failed', 'error', getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="editorial-card rounded-3xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h3 className="font-editorial text-2xl font-bold text-[#29231F]">
              Evidence &amp; Verification Status
            </h3>
            <p className="text-xs text-[#81766D]">
              Transparent provenance distinguishing explicit speech, visual observations, and items needing confirmation.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[11px] font-bold text-emerald-900">
            EXPLICIT: {explicitCount}
          </span>
          <span className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-[11px] font-bold text-sky-900">
            VISUALLY OBSERVED: {visualCount}
          </span>
          <span className="rounded-full border border-orange-200 bg-orange-50 px-3 py-1 text-[11px] font-bold text-[#9A4320]">
            NEEDS CONFIRMATION: {confirmCount}
          </span>
        </div>
      </div>

      {!readOnly && (
        <div className="mt-4 flex flex-wrap items-center justify-end gap-2.5 border-t border-[#D9B99B]/45 pt-4">
          <Link
            to={`/recipes/${recipe.id}/review`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3.5 py-2 text-xs font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
          >
            <Edit3 className="h-3.5 w-3.5 text-[#A65D3F]" />
            Edit Full Recipe
          </Link>
          <button
            type="button"
            disabled={busy || recipe.is_approved}
            onClick={handleVerify}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#A65D3F] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#8C4A30] disabled:opacity-65"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            {recipe.is_approved
              ? 'Verified & Approved'
              : busy
                ? 'Verifying...'
                : 'Verify & Approve Recipe'}
          </button>
        </div>
      )}
    </div>
  );
}

export default RecipeVerificationPanel;

import { AlertTriangle, Hand, Sparkles } from 'lucide-react';

const GESTURE_LABELS = {
  pinching_gesture: 'Pinching fingers / Chutki',
  handful_gesture: 'Handful / Mutthi bhar',
  spoon_measurement: 'Spoon measurement',
  pouring: 'Pouring action',
  stirring: 'Stirring & mixing',
  ingredient_addition: 'Adding ingredient by hand',
  approximate_hand_measure: 'Hand movement approx.',
  uncertain_or_not_visible: 'Gesture not visible',
};

export function GestureInsightCard({
  gestureType,
  visualEvidence,
  aiInterpretation,
  quantityDescription,
  uncertainty,
}) {
  const gestureLabel =
    GESTURE_LABELS[gestureType] ||
    (gestureType ? gestureType.replace(/_/g, ' ') : 'Visual gesture assessment');

  return (
    <div className="rounded-2xl border border-[#D9B99B]/65 bg-white p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F3ECE1] px-2.5 py-0.5 text-[11px] font-semibold text-[#7B432B]">
          <Hand className="h-3 w-3 text-[#A65D3F]" />
          {gestureLabel}
        </span>
        {quantityDescription && (
          <span className="inline-flex items-center gap-1 rounded-full bg-[#FAF7F0] px-2.5 py-0.5 font-mono text-[10px] font-medium text-[#A65D3F] ring-1 ring-[#D9B99B]/60">
            <Sparkles className="h-3 w-3" />
            {quantityDescription}
          </span>
        )}
      </div>

      <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
        <div className="rounded-xl bg-[#F4FAF6] p-2.5">
          <p className="text-[10px] font-bold uppercase tracking-wider text-[#265C3B]">
            Observed Visual Evidence
          </p>
          <p className="mt-1 text-xs leading-relaxed text-[#29231F]">
            {visualEvidence || 'No direct visual evidence captured in this frame.'}
          </p>
        </div>

        <div className="rounded-xl bg-[#FAF7F0] p-2.5">
          <p className="text-[10px] font-bold uppercase tracking-wider text-[#A65D3F]">
            AI Interpretation
          </p>
          <p className="mt-1 text-xs leading-relaxed text-[#5F544D]">
            {aiInterpretation || 'Confirm interpretation against the spoken wording.'}
          </p>
        </div>
      </div>

      {uncertainty && (
        <div className="mt-2 flex items-start gap-1.5 rounded-xl border border-amber-200 bg-[#FBF6EB] px-2.5 py-1.5 text-[11px] text-[#8C4A30]">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{uncertainty}</span>
        </div>
      )}
    </div>
  );
}

export default GestureInsightCard;

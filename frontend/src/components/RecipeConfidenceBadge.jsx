const VERIFICATION_STYLES = {
  explicit: {
    label: 'EXPLICIT',
    className: 'bg-emerald-50 text-emerald-900 border-emerald-200',
  },
  visually_observed: {
    label: 'VISUALLY OBSERVED',
    className: 'bg-sky-50 text-sky-900 border-sky-200',
  },
  needs_confirmation: {
    label: 'NEEDS CONFIRMATION',
    className: 'bg-orange-50 text-[#9A4320] border-orange-200',
  },
};

const SOURCE_LABELS = {
  audio: 'Speech',
  visual: 'Visual',
  both: 'Speech + Visual',
  user: 'User edited',
};

const CONF_STYLES = {
  high: 'bg-[#EBF4EE] text-[#265C3B] border-[#BBDAC6]',
  medium: 'bg-[#FBF3E6] text-[#845318] border-[#E7C7A5]',
  low: 'bg-[#FDF0ED] text-[#8E3524] border-[#E6B8AD]',
};

export function RecipeConfidenceBadge({
  verificationStatus = 'needs_confirmation',
  confidence = 'medium',
  source = 'both',
  timestamp = null,
}) {
  const vMeta = VERIFICATION_STYLES[verificationStatus] || VERIFICATION_STYLES.needs_confirmation;
  const cClass = CONF_STYLES[confidence] || CONF_STYLES.medium;
  const sLabel = SOURCE_LABELS[source] || source;

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span
        className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-bold tracking-wider ${vMeta.className}`}
      >
        {vMeta.label}
      </span>
      <span
        className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-medium capitalize ${cClass}`}
      >
        {confidence}
      </span>
      <span className="inline-flex items-center rounded-full bg-[#FAF7F0] px-2 py-0.5 text-[10px] font-medium text-[#6B5F57] ring-1 ring-[#D9B99B]/60">
        {sLabel}
      </span>
      {timestamp && (
        <span className="inline-flex items-center rounded-full bg-[#F3ECE1] px-2 py-0.5 font-mono text-[10px] text-[#7B432B]">
          {timestamp}
        </span>
      )}
    </div>
  );
}

export default RecipeConfidenceBadge;

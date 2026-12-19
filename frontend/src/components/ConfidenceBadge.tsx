import type { ConfidenceLevel, ObservationSource, QuantityStatus } from '../types/recipe';

const STATUS_META: Record<
  QuantityStatus,
  { label: string; className: string }
> = {
  explicitly_mentioned: {
    label: 'EXPLICIT',
    className: 'bg-emerald-50 text-emerald-900 border-emerald-200',
  },
  visually_observed: {
    label: 'VISUALLY OBSERVED',
    className: 'bg-sky-50 text-sky-900 border-sky-200',
  },
  ai_estimated: {
    label: 'NEEDS CONFIRMATION',
    className: 'bg-amber-50 text-amber-900 border-amber-200',
  },
  not_specified: {
    label: 'Not specified',
    className: 'bg-[#F3ECE1] text-[#5F544D] border-[#D9B99B]',
  },
  needs_confirmation: {
    label: 'NEEDS CONFIRMATION',
    className: 'bg-orange-50 text-[#9A4320] border-orange-200',
  },
};

export function QuantityStatusBadge({ status }: { status: QuantityStatus }) {
  const info = STATUS_META[status] ?? STATUS_META.not_specified;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${info.className}`}
    >
      {info.label}
    </span>
  );
}

export function ConfidenceBadge({ confidence }: { confidence: ConfidenceLevel }) {
  const styles: Record<ConfidenceLevel, string> = {
    high: 'bg-[#EBF4EE] text-[#265C3B] border-[#BBDAC6]',
    medium: 'bg-[#FBF3E6] text-[#845318] border-[#E7C7A5]',
    low: 'bg-[#FDF0ED] text-[#8E3524] border-[#E6B8AD]',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${styles[confidence]}`}
    >
      {confidence} confidence
    </span>
  );
}

export function SourceBadge({ source }: { source: ObservationSource }) {
  const labels: Record<ObservationSource, string> = {
    audio: 'Spoken Audio',
    visual: 'Visual Cue',
    both: 'Audio + Visual',
    user: 'Family Verified',
  };
  return (
    <span className="inline-flex items-center rounded-full bg-[#FAF7F0] px-2 py-0.5 text-[11px] font-medium text-[#81766D] ring-1 ring-[#D9B99B]/60">
      {labels[source]}
    </span>
  );
}

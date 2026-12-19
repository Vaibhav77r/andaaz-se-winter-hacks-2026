import { Camera, Flame } from 'lucide-react';

export function CookingStageCard({
  stage,
  visualCue,
  timestamp,
  uncertainty,
  onClick,
  active = false,
}) {
  return (
    <div
      onClick={onClick}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
      onKeyDown={onClick ? (e) => (e.key === 'Enter' || e.key === ' ') && onClick() : undefined}
      className={`rounded-2xl border p-3 transition ${
        active
          ? 'border-[#A65D3F] bg-[#FAF7F0] shadow-xs'
          : 'border-[#D9B99B]/60 bg-white hover:border-[#A65D3F]/60'
      } ${onClick ? 'cursor-pointer' : ''}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#7B432B]">
          <Flame className="h-3.5 w-3.5 text-[#A65D3F]" />
          {stage || 'Cooking Stage'}
        </span>
        {timestamp && (
          <span className="rounded-full bg-[#F3ECE1] px-2 py-0.5 font-mono text-[10px] text-[#7B432B]">
            {timestamp}
          </span>
        )}
      </div>
      {visualCue && (
        <p className="mt-1.5 flex items-start gap-1.5 text-xs leading-relaxed text-[#5F544D]">
          <Camera className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#A65D3F]" />
          <span>{visualCue}</span>
        </p>
      )}
      {uncertainty && (
        <p className="mt-1.5 rounded-lg bg-[#FBF6EB] px-2 py-1 text-[11px] text-[#8C4A30]">
          {uncertainty}
        </p>
      )}
    </div>
  );
}

export default CookingStageCard;

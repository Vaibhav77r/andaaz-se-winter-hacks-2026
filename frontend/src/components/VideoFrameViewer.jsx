import { AlertTriangle, Camera } from 'lucide-react';

export function VideoFrameViewer({ frames = [], activeFrameUrl = null, onSelectFrame }) {
  if (!frames || frames.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-[#D9B99B] bg-[#FAF7F0] p-5 text-center text-xs text-[#81766D]">
        <Camera className="mx-auto h-6 w-6 text-[#D9B99B]" />
        <p className="mt-2 font-semibold text-[#29231F]">No Extracted Video Frames</p>
        <p className="mt-0.5">Audio-only uploads do not include video frames.</p>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-[#D9B99B]/65 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-wider text-[#A65D3F]">
          Sampled Video Frames ({frames.length})
        </p>
        <span className="text-[11px] text-[#81766D]">
          Click any frame to highlight its matching transcript
        </span>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
        {frames.map((frame) => {
          const isActive = activeFrameUrl && frame.frame_url === activeFrameUrl;
          return (
            <button
              key={`${frame.frame_name}-${frame.timestamp || '0'}`}
              type="button"
              onClick={() => onSelectFrame && onSelectFrame(frame)}
              className={`group overflow-hidden rounded-2xl border text-left transition ${
                isActive
                  ? 'border-[#A65D3F] ring-2 ring-[#A65D3F]/30'
                  : 'border-[#D9B99B]/60 hover:border-[#A65D3F]/70'
              }`}
            >
              <div className="relative h-24 w-full bg-[#F3ECE1]">
                <img
                  src={frame.frame_url}
                  alt={frame.cooking_stage || frame.frame_name}
                  className="h-full w-full object-cover transition-transform group-hover:scale-105"
                  onError={(e) => {
                    e.currentTarget.src = '/images/hero-kitchen.jpg';
                  }}
                />
                {frame.timestamp && (
                  <span className="absolute bottom-1.5 left-1.5 rounded-md bg-[#29231F]/80 px-1.5 py-0.5 font-mono text-[10px] text-white">
                    {frame.timestamp}
                  </span>
                )}
              </div>
              <div className="p-2">
                <p className="truncate text-[11px] font-semibold text-[#29231F]">
                  {frame.cooking_stage || frame.frame_name}
                </p>
                {frame.matched_segment_text && (
                  <p
                    className="mt-0.5 line-clamp-1 text-[10px] italic text-[#5F544D]"
                    title={frame.matched_segment_text}
                  >
                    &ldquo;{frame.matched_segment_text}&rdquo;
                  </p>
                )}
                {frame.quality_warning ? (
                  <p className="mt-0.5 flex items-center gap-1 text-[10px] text-[#9A4320]">
                    <AlertTriangle className="h-3 w-3 shrink-0" />
                    <span className="truncate">Low light / blur</span>
                  </p>
                ) : frame.brightness_score !== null && frame.brightness_score !== undefined ? (
                  <p className="mt-0.5 text-[10px] text-[#81766D]">
                    Luma {frame.brightness_score} · Clear
                  </p>
                ) : (
                  <p className="mt-0.5 text-[10px] text-[#81766D]">Sample keyframe</p>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default VideoFrameViewer;

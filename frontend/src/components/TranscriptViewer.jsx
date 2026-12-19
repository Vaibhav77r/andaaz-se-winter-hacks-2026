import { useEffect, useState } from 'react';
import { Globe2, Languages, Sparkles } from 'lucide-react';
import { fetchRecipeTranscript } from '../api/client';

export function TranscriptViewer({
  recipeId,
  language,
  transcript,
  translation,
  onTranslate,
  translating = false,
  hideTranslateAction = false,
  onSelectSegment,
}) {
  const [tab, setTab] = useState('original');
  const [details, setDetails] = useState(null);

  useEffect(() => {
    let active = true;
    if (!recipeId) return;
    fetchRecipeTranscript(recipeId)
      .then((data) => {
        if (active) setDetails(data);
      })
      .catch(() => {
        // Fallback gracefully to props
      });
    return () => {
      active = false;
    };
  }, [recipeId, translation]);

  const culturalExpressions = details?.cultural_expressions || [];
  const segments = details?.segments || [];

  return (
    <div className="editorial-card rounded-3xl p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
            Preserved Recording Transcript
          </h2>
          <p className="inline-flex items-center gap-1 text-xs text-[#81766D]">
            <Globe2 className="h-3.5 w-3.5 text-[#A65D3F]" />
            Original language preserved: <strong>{language}</strong>
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setTab('original')}
            className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
              tab === 'original' ? 'bg-[#A65D3F] text-white' : 'bg-[#F3ECE1] text-[#29231F]'
            }`}
          >
            Original ({language})
          </button>
          <button
            type="button"
            onClick={() => setTab('translation')}
            className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
              tab === 'translation' ? 'bg-[#A65D3F] text-white' : 'bg-[#F3ECE1] text-[#29231F]'
            }`}
          >
            English Translation
          </button>
        </div>
      </div>

      {tab === 'original' ? (
        <div className="mt-4 space-y-3">
          <p className="whitespace-pre-wrap rounded-2xl bg-[#FAF7F0] p-4 text-sm leading-relaxed text-[#29231F]">
            {transcript || 'No spoken transcript was recorded for this entry.'}
          </p>

          {segments.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#81766D]">
                Timestamped Speech Segments
              </p>
              {segments.map((seg, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onSelectSegment && onSelectSegment(seg)}
                  className="flex w-full items-start gap-2.5 rounded-xl border border-[#D9B99B]/50 bg-white px-3 py-2 text-left text-xs transition hover:border-[#A65D3F]"
                >
                  <span className="shrink-0 rounded-md bg-[#F3ECE1] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#7B432B]">
                    {seg.start_time || '0.0s'}
                  </span>
                  <span className="text-[#29231F]">{seg.text}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      ) : translation ? (
        <p className="mt-4 whitespace-pre-wrap rounded-2xl bg-[#FAF7F0] p-4 text-sm leading-relaxed text-[#29231F]">
          {translation}
        </p>
      ) : (
        <div className="mt-4 rounded-2xl bg-[#FAF7F0] p-5 text-center">
          <p className="text-sm text-[#81766D]">
            No English translation generated yet for this recipe.
          </p>
          {!hideTranslateAction && onTranslate && (
            <button
              type="button"
              onClick={onTranslate}
              disabled={translating}
              className="mt-3 inline-flex items-center gap-2 rounded-xl bg-[#A65D3F] px-4 py-2 text-xs font-semibold text-white"
            >
              <Languages className="h-4 w-4" />
              {translating ? 'Translating...' : 'Generate English Translation'}
            </button>
          )}
        </div>
      )}

      {culturalExpressions.length > 0 && (
        <div className="mt-5 rounded-2xl border border-[#D9B99B]/60 bg-[#FBF6EB] p-4">
          <p className="inline-flex items-center gap-1.5 text-xs font-bold text-[#7B432B]">
            <Sparkles className="h-3.5 w-3.5 text-[#A65D3F]" />
            Preserved Cultural Expressions
          </p>
          <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
            {culturalExpressions.map((item) => (
              <div key={item.expression} className="rounded-xl bg-white/85 px-3 py-2 text-xs">
                <p className="font-semibold text-[#A65D3F]">{item.expression}</p>
                <p className="mt-0.5 text-[11px] text-[#5F544D]">{item.meaning}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default TranscriptViewer;

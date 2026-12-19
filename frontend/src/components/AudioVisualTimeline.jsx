import { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Check,
  Edit3,
  EyeOff,
  MessageSquareQuote,
  Play,
  Save,
  Video,
  X,
} from 'lucide-react';
import {
  fetchRecipeTimeline,
  getApiErrorMessage,
  updateRecipeCookingEvent,
} from '../api/client';
import { useToast } from '../context/ToastContext';
import { CookingStageCard } from './CookingStageCard';
import { GestureInsightCard } from './GestureInsightCard';
import { RecipeConfidenceBadge } from './RecipeConfidenceBadge';
import { VideoFrameViewer } from './VideoFrameViewer';

function mapStepToFallbackEvent(step, recipe) {
  return {
    id: `fallback-${step.step_number}`,
    recipe_id: recipe.id,
    event_index: step.step_number,
    timestamp: step.timestamp || null,
    timestamp_seconds: step.timestamp_seconds ?? parseTimestampSeconds(step.timestamp),
    transcript: step.spoken_instruction || step.instruction,
    translated_transcript:
      recipe.language && recipe.language.toLowerCase() !== 'english' ? step.instruction : null,
    detected_action: step.detected_action || step.stage || 'Cooking action',
    gesture_type: step.gesture_type || 'uncertain_or_not_visible',
    ingredient: null,
    quantity_description: step.approximate_quantity || null,
    visual_evidence: step.detected_action || step.visual_cue || null,
    frame_url: step.frame_url || null,
    cooking_stage: step.stage || null,
    visual_cue: step.visual_cue || null,
    ai_interpretation: step.ai_interpretation || step.instruction,
    confidence: step.confidence || 'medium',
    source: step.frame_url ? 'both' : 'audio',
    verification_status:
      step.visibility === 'clearly_visible' ? 'visually_observed' : 'needs_confirmation',
    visibility: step.visibility || 'uncertain',
    uncertainty: step.uncertainty_explanation || null,
    user_edited: false,
  };
}

/**
 * @param {{
 *   recipe: any,
 *   hideMediaPlayer?: boolean,
 *   readOnly?: boolean,
 *   onEventsLoaded?: (events: any[]) => void,
 *   focusTimestampSeconds?: number | null,
 * }} props
 */
export function AudioVisualTimeline({
  recipe,
  hideMediaPlayer = false,
  readOnly = false,
  onEventsLoaded,
  focusTimestampSeconds = null,
}) {
  const { showToast } = useToast();
  const [timeline, setTimeline] = useState(null);
  const [activeEventId, setActiveEventId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [savingEdit, setSavingEdit] = useState(false);

  const videoRef = useRef(null);
  const playerContainerRef = useRef(null);
  const rowRefs = useRef({});

  useEffect(() => {
    let active = true;
    if (!recipe?.id) return;
    fetchRecipeTimeline(recipe.id)
      .then((data) => {
        if (!active) return;
        setTimeline(data);
        if (data.cooking_events?.length) {
          setActiveEventId((prev) => prev || data.cooking_events[0].id);
        }
        if (onEventsLoaded) onEventsLoaded(data.cooking_events || []);
      })
      .catch(() => {
        // Fallback gracefully to recipe.steps (e.g., unit tests or share mocks)
      });
    return () => {
      active = false;
    };
  }, [recipe?.id, recipe?.updated_at]);

  const events = useMemo(() => {
    if (timeline?.cooking_events?.length) {
      return timeline.cooking_events;
    }
    return (recipe?.steps || []).map((s) => mapStepToFallbackEvent(s, recipe));
  }, [timeline, recipe]);

  const frames = useMemo(() => {
    if (timeline?.frames?.length) return timeline.frames;
    const seen = new Set();
    return events
      .filter((ev) => ev.frame_url && !seen.has(ev.frame_url) && seen.add(ev.frame_url))
      .map((ev, idx) => ({
        frame_name: `frame_${idx + 1}.jpg`,
        frame_url: ev.frame_url,
        timestamp: ev.timestamp,
        timestamp_seconds: ev.timestamp_seconds,
        cooking_stage: ev.cooking_stage,
        gesture_type: ev.gesture_type,
        brightness_score: null,
        blur_score: null,
        quality_warning: null,
      }));
  }, [timeline, events]);

  const activeEvent =
    events.find((ev) => ev.id === activeEventId) || events[0] || null;

  useEffect(() => {
    if (focusTimestampSeconds === null || focusTimestampSeconds === undefined || !events.length) {
      return;
    }
    const nearest = events.reduce((best, ev) => {
      const evSec = ev.timestamp_seconds ?? parseTimestampSeconds(ev.timestamp) ?? 9999;
      const bestSec = best.timestamp_seconds ?? parseTimestampSeconds(best.timestamp) ?? 9999;
      return Math.abs(evSec - focusTimestampSeconds) < Math.abs(bestSec - focusTimestampSeconds)
        ? ev
        : best;
    }, events[0]);
    handleSelectEvent(nearest, true);
  }, [focusTimestampSeconds]);

  if (!events.length || !activeEvent) {
    return null;
  }

  const effectiveMediaUrl = hideMediaPlayer
    ? null
    : timeline?.media_url ?? recipe?.media_url ?? null;
  const hasVideoSource =
    Boolean(effectiveMediaUrl) &&
    (effectiveMediaUrl.includes('sample-video') ||
      frames.length > 0 ||
      events.some((ev) => Boolean(ev.frame_url)));

  const handleSelectEvent = (ev, scrollToRow = false) => {
    setActiveEventId(ev.id);
    const targetSec = ev.timestamp_seconds ?? parseTimestampSeconds(ev.timestamp);
    if (videoRef.current && targetSec !== null) {
      try {
        videoRef.current.currentTime = targetSec;
        void videoRef.current.play().catch(() => {});
      } catch {
        // Ignore seek error before metadata ready
      }
    }
    if (scrollToRow && rowRefs.current[ev.id]?.scrollIntoView) {
      rowRefs.current[ev.id].scrollIntoView({ behavior: 'smooth', block: 'center' });
    } else if (playerContainerRef.current?.scrollIntoView) {
      playerContainerRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  const handleSelectFrame = (frame) => {
    const frameSec = frame.timestamp_seconds ?? parseTimestampSeconds(frame.timestamp);
    let matched = events.find((ev) => ev.frame_url === frame.frame_url) || null;
    if (!matched && frameSec !== null) {
      let bestDelta = Infinity;
      for (const ev of events) {
        const evSec = ev.timestamp_seconds ?? parseTimestampSeconds(ev.timestamp);
        if (evSec === null) continue;
        const delta = Math.abs(evSec - frameSec);
        if (delta < bestDelta) {
          bestDelta = delta;
          matched = ev;
        }
      }
    }
    if (!matched) {
      matched = events.find((ev) => ev.timestamp && ev.timestamp === frame.timestamp) || null;
    }
    if (matched) {
      handleSelectEvent(matched, true);
    }
  };

  const beginEdit = (ev) => {
    setEditingId(ev.id);
    setEditForm({
      detected_action: ev.detected_action || '',
      ingredient: ev.ingredient || '',
      quantity_description: ev.quantity_description || '',
      visual_evidence: ev.visual_evidence || '',
      ai_interpretation: ev.ai_interpretation || '',
      uncertainty: ev.uncertainty || '',
      confidence: ev.confidence || 'medium',
      verification_status: ev.verification_status || 'needs_confirmation',
    });
  };

  const saveEdit = async (ev) => {
    if (ev.id.startsWith('fallback-')) {
      showToast('Edit Unavailable', 'info', 'Save the recipe first to persist individual events.');
      return;
    }
    setSavingEdit(true);
    try {
      const updated = await updateRecipeCookingEvent(recipe.id, ev.id, editForm);
      setTimeline((prev) =>
        prev
          ? {
              ...prev,
              cooking_events: prev.cooking_events.map((item) =>
                item.id === updated.id ? updated : item
              ),
            }
          : prev
      );
      setEditingId(null);
      showToast('Observation Updated', 'success', 'Saved your correction to the database.');
      if (onEventsLoaded && timeline) {
        onEventsLoaded(
          timeline.cooking_events.map((item) => (item.id === updated.id ? updated : item))
        );
      }
    } catch (err) {
      showToast('Update Failed', 'error', getApiErrorMessage(err));
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <section
      aria-label="Audio + Visual Timeline"
      className="editorial-card rounded-3xl p-6 sm:p-8"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#D9B99B]/45 pb-5">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
            <Video className="h-3.5 w-3.5" />
            Audio + Visual Cooking Understanding
          </span>
          <h2 className="font-editorial mt-1.5 text-3xl font-bold text-[#29231F]">
            Synchronized Speech &amp; Gesture Timeline
          </h2>
          <p className="mt-1 text-xs text-[#5F544D]">
            Click any spoken instruction to jump to the video moment, or click any frame below to
            highlight its matching transcript and gesture insight.
          </p>
        </div>

        <div className="rounded-2xl border border-[#D9B99B]/70 bg-[#FAF7F0] px-3.5 py-2 text-xs text-[#5F544D]">
          <span className="font-semibold text-[#29231F]">Accuracy Rule:</span> Observed actions
          are separated from AI interpretations; invisible actions are labeled uncertain.
        </div>
      </div>

      {/* Active Moment Inspector & Video Player */}
      <div
        ref={playerContainerRef}
        className="mt-6 grid gap-5 rounded-3xl border border-[#D9B99B]/70 bg-[#FAF7F0] p-4 sm:p-5 lg:grid-cols-12"
      >
        <div className="lg:col-span-6">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-[#81766D]">
            <span>
              ACTIVE MOMENT · STEP {activeEvent.event_index}{' '}
              {activeEvent.timestamp ? `(${activeEvent.timestamp})` : ''}
            </span>
            {activeEvent.user_edited && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-900">
                <Check className="h-3 w-3" />
                User Edited
              </span>
            )}
          </div>

          <div className="mt-2.5 overflow-hidden rounded-2xl border border-[#D9B99B]/70 bg-[#29231F]">
            {hasVideoSource && effectiveMediaUrl ? (
              <video
                ref={videoRef}
                src={effectiveMediaUrl}
                controls
                playsInline
                preload="metadata"
                className="aspect-video w-full object-contain"
              />
            ) : activeEvent.frame_url ? (
              <img
                src={activeEvent.frame_url}
                alt={`Frame at ${activeEvent.timestamp || `Step ${activeEvent.event_index}`}`}
                className="aspect-video w-full object-cover"
                onError={(e) => {
                  e.currentTarget.src = '/images/hero-kitchen.jpg';
                }}
              />
            ) : (
              <div className="flex aspect-video w-full flex-col items-center justify-center bg-[#F3ECE1] p-6 text-center text-[#81766D]">
                <EyeOff className="h-8 w-8 text-[#A65D3F]/70" />
                <p className="mt-2 text-sm font-semibold text-[#29231F]">
                  No Video Frame Captured at This Moment
                </p>
                <p className="mt-1 max-w-xs text-xs">
                  {activeEvent.uncertainty ||
                    'Audio-only recording or outside sampled video frames; rely on spoken guidance.'}
                </p>
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-col justify-between space-y-3 lg:col-span-6">
          <div className="space-y-3">
            <RecipeConfidenceBadge
              verificationStatus={activeEvent.verification_status}
              confidence={activeEvent.confidence}
              source={activeEvent.source}
              timestamp={activeEvent.timestamp}
            />

            {activeEvent.transcript && (
              <div className="rounded-2xl border border-[#D9B99B]/60 bg-white p-3">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#81766D]">
                  Spoken Quote ({recipe.language})
                </p>
                <p className="mt-1 text-sm italic text-[#29231F]">
                  &ldquo;{activeEvent.transcript}&rdquo;
                </p>
                {activeEvent.translated_transcript && (
                  <p className="mt-1.5 border-t border-[#D9B99B]/40 pt-1.5 text-xs text-[#5F544D]">
                    <strong>English:</strong> {activeEvent.translated_transcript}
                  </p>
                )}
              </div>
            )}

            <GestureInsightCard
              gestureType={activeEvent.gesture_type}
              visualEvidence={activeEvent.visual_evidence}
              aiInterpretation={activeEvent.ai_interpretation}
              quantityDescription={activeEvent.quantity_description}
              uncertainty={activeEvent.uncertainty}
            />

            <CookingStageCard
              stage={activeEvent.cooking_stage}
              visualCue={activeEvent.visual_cue}
              timestamp={activeEvent.timestamp}
              active
            />
          </div>
        </div>
      </div>

      {/* Clickable Video Frame Gallery */}
      {frames.length > 0 && (
        <div className="mt-5">
          <VideoFrameViewer
            frames={frames}
            activeFrameUrl={activeEvent.frame_url}
            onSelectFrame={handleSelectFrame}
          />
        </div>
      )}

      {/* Split Synchronized Timeline Rows */}
      <div className="mt-7 space-y-4">
        <div className="hidden grid-cols-12 gap-4 px-2 text-[11px] font-bold uppercase tracking-wider text-[#81766D] md:grid">
          <div className="col-span-6">
            Left Panel · Timestamp, Original Speech, Translation &amp; Ingredients
          </div>
          <div className="col-span-6">
            Right Panel · Frame, Detected Action, Stage Cue, Quantity &amp; Confidence
          </div>
        </div>

        {events.map((ev) => {
          const isSelected = ev.id === activeEvent.id;
          const isEditing = editingId === ev.id;
          const isUncertain =
            ev.visibility === 'uncertain' ||
            ev.visibility === 'not_visible' ||
            Boolean(ev.uncertainty);

          return (
            <div
              key={ev.id}
              ref={(el) => {
                rowRefs.current[ev.id] = el;
              }}
              className={`rounded-3xl border p-4 transition ${
                isSelected
                  ? 'border-[#A65D3F] bg-[#FAF7F0] shadow-md ring-1 ring-[#A65D3F]/25'
                  : 'border-[#D9B99B]/60 bg-white hover:border-[#A65D3F]/70 hover:bg-[#FAF7F0]/45'
              }`}
            >
              <div className="grid gap-4 md:grid-cols-12">
                {/* LEFT PANEL */}
                <button
                  type="button"
                  onClick={() => handleSelectEvent(ev, false)}
                  aria-pressed={isSelected}
                  className="flex flex-col justify-between space-y-2.5 text-left md:col-span-6 md:border-r md:border-[#D9B99B]/45 md:pr-4"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#A65D3F] font-mono text-xs font-bold text-white">
                          {ev.event_index}
                        </span>
                        <span className="rounded-full bg-[#F3ECE1] px-2.5 py-0.5 font-mono text-xs font-semibold text-[#7B432B]">
                          {ev.timestamp || 'No timestamp'}
                        </span>
                        {ev.ingredient && (
                          <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-[#29231F] ring-1 ring-[#D9B99B]/60">
                            {ev.ingredient}
                          </span>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#A65D3F]">
                        <Play className="h-3 w-3" />
                        {hasVideoSource ? 'Jump to Video' : 'Inspect'}
                      </span>
                    </div>

                    <p className="mt-3 text-sm font-semibold leading-relaxed text-[#29231F]">
                      {ev.ai_interpretation || ev.detected_action}
                    </p>

                    {ev.transcript && (
                      <div className="mt-2.5 flex items-start gap-2 rounded-2xl bg-[#F4EDE2]/75 px-3 py-2 text-xs text-[#5F544D]">
                        <MessageSquareQuote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#A65D3F]" />
                        <div>
                          <span className="font-semibold text-[#29231F]">Original speech:</span>{' '}
                          <span className="italic">&ldquo;{ev.transcript}&rdquo;</span>
                          {ev.translated_transcript && (
                            <p className="mt-1 text-[11px] text-[#5F544D]">
                              <strong>Translated:</strong> {ev.translated_transcript}
                            </p>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                </button>

                {/* RIGHT PANEL */}
                <div className="flex flex-col gap-3 sm:flex-row md:col-span-6 md:pl-1">
                  <button
                    type="button"
                    onClick={() => handleSelectEvent(ev, false)}
                    className="w-full shrink-0 overflow-hidden rounded-2xl border border-[#D9B99B]/60 bg-[#F3ECE1] sm:w-36"
                  >
                    {ev.frame_url ? (
                      <img
                        src={ev.frame_url}
                        alt={`Step ${ev.event_index} frame`}
                        className="h-28 w-full object-cover"
                        onError={(e) => {
                          e.currentTarget.src = '/images/hero-kitchen.jpg';
                        }}
                      />
                    ) : (
                      <div className="flex h-28 flex-col items-center justify-center p-2 text-center text-[11px] text-[#81766D]">
                        <EyeOff className="h-5 w-5 text-[#A65D3F]/60" />
                        <span className="mt-1">No Frame</span>
                      </div>
                    )}
                  </button>

                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <RecipeConfidenceBadge
                        verificationStatus={ev.verification_status}
                        confidence={ev.confidence}
                        source={ev.source}
                      />
                      {!readOnly && !ev.id.startsWith('fallback-') && !isEditing && (
                        <button
                          type="button"
                          onClick={() => beginEdit(ev)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#D9B99B] bg-white px-2 py-1 text-[10px] font-semibold text-[#7B432B] hover:bg-[#FAF7F0]"
                        >
                          <Edit3 className="h-3 w-3 text-[#A65D3F]" />
                          Edit
                        </button>
                      )}
                    </div>

                    <p className="text-xs leading-relaxed text-[#29231F]">
                      <strong>Action:</strong> {ev.detected_action || 'Not captured'}
                    </p>

                    {ev.visual_cue && (
                      <p className="text-xs text-[#5F544D]">
                        <strong>Cue:</strong> {ev.visual_cue}
                      </p>
                    )}

                    {ev.quantity_description && (
                      <p className="text-[11px] font-medium text-[#7B432B]">
                        <strong>Quantity:</strong> {ev.quantity_description}
                      </p>
                    )}

                    {isUncertain && ev.uncertainty && (
                      <p className="flex items-start gap-1 rounded-xl bg-[#FBF6EB] px-2.5 py-1.5 text-[11px] text-[#8C4A30]">
                        <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                        <span>{ev.uncertainty}</span>
                      </p>
                    )}
                  </div>
                </div>
              </div>

              {/* Inline User Correction Editor */}
              {isEditing && (
                <div className="mt-4 space-y-2.5 rounded-2xl border border-[#A65D3F]/40 bg-white p-4">
                  <p className="text-xs font-bold text-[#A65D3F]">
                    Correct AI Cooking Observation (Step {ev.event_index})
                  </p>
                  <div className="grid gap-2.5 sm:grid-cols-2">
                    <input
                      type="text"
                      value={editForm.detected_action}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, detected_action: e.target.value }))
                      }
                      placeholder="Detected action"
                      className="rounded-xl border border-[#D9B99B] px-3 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    />
                    <input
                      type="text"
                      value={editForm.ingredient}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, ingredient: e.target.value }))
                      }
                      placeholder="Ingredient"
                      className="rounded-xl border border-[#D9B99B] px-3 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    />
                  </div>
                  <div className="grid gap-2.5 sm:grid-cols-3">
                    <input
                      type="text"
                      value={editForm.quantity_description}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, quantity_description: e.target.value }))
                      }
                      placeholder="Quantity description (e.g., Small pinch)"
                      className="rounded-xl border border-[#D9B99B] px-3 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    />
                    <select
                      value={editForm.confidence}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, confidence: e.target.value }))
                      }
                      className="rounded-xl border border-[#D9B99B] px-2.5 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    >
                      <option value="high">High confidence</option>
                      <option value="medium">Medium confidence</option>
                      <option value="low">Low confidence</option>
                    </select>
                    <select
                      value={editForm.verification_status}
                      onChange={(e) =>
                        setEditForm((prev) => ({
                          ...prev,
                          verification_status: e.target.value,
                        }))
                      }
                      className="rounded-xl border border-[#D9B99B] px-2.5 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    >
                      <option value="explicit">EXPLICIT</option>
                      <option value="visually_observed">VISUALLY OBSERVED</option>
                      <option value="needs_confirmation">NEEDS CONFIRMATION</option>
                    </select>
                  </div>
                  <input
                    type="text"
                    value={editForm.ai_interpretation}
                    onChange={(e) =>
                      setEditForm((prev) => ({ ...prev, ai_interpretation: e.target.value }))
                    }
                    placeholder="Normalized instruction / AI interpretation"
                    className="w-full rounded-xl border border-[#D9B99B] px-3 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                  />
                  <input
                    type="text"
                    value={editForm.uncertainty}
                    onChange={(e) =>
                      setEditForm((prev) => ({ ...prev, uncertainty: e.target.value }))
                    }
                    placeholder="Uncertainty note (optional)"
                    className="w-full rounded-xl border border-amber-200 bg-[#FBF6EB]/70 px-3 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                  />
                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="inline-flex items-center gap-1 rounded-xl border border-[#D9B99B] px-3 py-1.5 text-xs font-semibold"
                    >
                      <X className="h-3.5 w-3.5" />
                      Cancel
                    </button>
                    <button
                      type="button"
                      disabled={savingEdit}
                      onClick={() => saveEdit(ev)}
                      className="inline-flex items-center gap-1 rounded-xl bg-[#A65D3F] px-4 py-1.5 text-xs font-semibold text-white"
                    >
                      <Save className="h-3.5 w-3.5" />
                      {savingEdit ? 'Saving...' : 'Save Correction'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function parseTimestampSeconds(label) {
  if (!label) return null;
  const trimmed = String(label).trim();
  if (trimmed.endsWith('s')) {
    const val = Number.parseFloat(trimmed.slice(0, -1));
    return Number.isFinite(val) ? val : null;
  }
  const parts = trimmed.split(':').map((p) => Number.parseFloat(p));
  if (parts.some((n) => Number.isNaN(n))) return null;
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return null;
}

export default AudioVisualTimeline;

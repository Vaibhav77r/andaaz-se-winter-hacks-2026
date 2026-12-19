import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  Clock,
  Download,
  Edit3,
  Globe2,
  Share2,
  Trash2,
  User,
} from 'lucide-react';
import {
  deleteRecipe,
  downloadRecipePdf,
  fetchRecipe,
  fetchSharedRecipe,
  getApiErrorMessage,
  shareRecipe,
  translateRecipe,
} from '../api/client';
import { AudioVisualTimeline } from '../components/AudioVisualTimeline.jsx';
import {
  ConfidenceBadge,
  QuantityStatusBadge,
  SourceBadge,
} from '../components/ConfidenceBadge';
import { ConfirmModal } from '../components/ConfirmModal';
import { FamilyMemoryCard } from '../components/FamilyMemoryCard.jsx';
import { RecipeVerificationPanel } from '../components/RecipeVerificationPanel.jsx';
import { ShareModal } from '../components/ShareModal';
import { TranscriptViewer } from '../components/TranscriptViewer.jsx';
import { useToast } from '../context/ToastContext';
import type { CookingEvent, Recipe } from '../types/recipe';

export function RecipeDetailsPage({ sharedMode = false }: { sharedMode?: boolean }) {
  const { id, token } = useParams<{ id: string; token: string }>();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(true);
  const [checkedIngredients, setCheckedIngredients] = useState<Record<number, boolean>>({});
  const [cookingEvents, setCookingEvents] = useState<CookingEvent[]>([]);
  const [focusTimestampSeconds, setFocusTimestampSeconds] = useState<number | null>(null);
  const [translating, setTranslating] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [shareUrl, setShareUrl] = useState<string | null>(null);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    const loader = sharedMode && token ? fetchSharedRecipe(token) : id ? fetchRecipe(id) : null;
    if (!loader) {
      setLoading(false);
      return;
    }
    loader
      .then((data) => {
        if (active) setRecipe(data);
      })
      .catch((err) => {
        if (active) showToast('Recipe Unavailable', 'error', getApiErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id, sharedMode, showToast, token]);

  const handleDownloadPdf = async () => {
    if (!recipe) return;
    setExportingPdf(true);
    try {
      await downloadRecipePdf(recipe.id, recipe.title);
      showToast('PDF Exported', 'success', 'Saved printable recipe PDF.');
    } catch (err) {
      showToast('PDF Export Failed', 'error', getApiErrorMessage(err));
    } finally {
      setExportingPdf(false);
    }
  };

  const handleTranslate = async () => {
    if (!recipe) return;
    setTranslating(true);
    try {
      const updated = await translateRecipe(recipe.id, 'English');
      setRecipe(updated);
      showToast('Translated to English', 'success');
    } catch (err) {
      showToast('Translation Failed', 'error', getApiErrorMessage(err));
    } finally {
      setTranslating(false);
    }
  };

  const handleShare = async () => {
    if (!recipe) return;
    try {
      const res = await shareRecipe(recipe.id);
      setShareUrl(`${window.location.origin}${res.share_path}`);
    } catch (err) {
      showToast('Share Failed', 'error', getApiErrorMessage(err));
    }
  };

  const handleDelete = async () => {
    if (!recipe) return;
    setDeleting(true);
    try {
      await deleteRecipe(recipe.id);
      showToast('Recipe Deleted', 'info', `Removed "${recipe.title}".`);
      navigate('/explore');
    } catch (err) {
      showToast('Delete Failed', 'error', getApiErrorMessage(err));
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12 text-center text-sm text-[#81766D]">
        Loading heirloom recipe...
      </div>
    );
  }

  if (!recipe) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <h1 className="font-editorial text-4xl font-bold text-[#29231F]">Recipe Not Found</h1>
        <p className="mt-2 text-sm text-[#81766D]">
          The requested recipe or share link may have been removed.
        </p>
        <Link
          to="/explore"
          className="mt-5 inline-flex items-center gap-2 rounded-xl bg-[#A65D3F] px-5 py-2.5 text-sm font-semibold text-white"
        >
          Back to Explore Recipes
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to="/explore"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#81766D] hover:text-[#A65D3F]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Cookbook
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          {!sharedMode && (
            <Link
              to={`/recipes/${recipe.id}/review`}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3.5 py-2 text-xs font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
            >
              <Edit3 className="h-3.5 w-3.5 text-[#A65D3F]" />
              Edit Recipe
            </Link>
          )}
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={exportingPdf}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#A65D3F] px-4 py-2 text-xs font-semibold text-white hover:bg-[#8C4A30]"
          >
            <Download className="h-3.5 w-3.5" />
            {exportingPdf ? 'Preparing PDF...' : 'Download PDF'}
          </button>
          {!sharedMode && (
            <>
              <button
                type="button"
                onClick={handleShare}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3.5 py-2 text-xs font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
              >
                <Share2 className="h-3.5 w-3.5 text-[#A65D3F]" />
                Share
              </button>
              <button
                type="button"
                onClick={() => setConfirmDeleteOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-white px-3.5 py-2 text-xs font-semibold text-[#8E3524] hover:bg-[#FDF0ED]"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>
            </>
          )}
        </div>
      </div>

      {/* Editorial Hero Card */}
      <div className="editorial-card mt-6 overflow-hidden rounded-[2rem]">
        <div className="grid md:grid-cols-12">
          <div className="md:col-span-5">
            <img
              src={recipe.cover_image_url || '/images/hero-kitchen.jpg'}
              alt={recipe.title}
              className="h-64 w-full object-cover md:h-full"
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).src = '/images/hero-kitchen.jpg';
              }}
            />
          </div>
          <div className="p-6 sm:p-8 md:col-span-7">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[#F3ECE1] px-3 py-1 text-[11px] font-semibold text-[#7B432B]">
                {recipe.is_demo ? 'Demo Sample' : 'Family Recording'}
              </span>
              {recipe.is_approved && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-[11px] font-semibold text-emerald-900">
                  <CheckCircle2 className="h-3 w-3" />
                  Family Approved
                </span>
              )}
              <ConfidenceBadge confidence={recipe.confidence_summary.overall_confidence} />
            </div>

            <h1 className="font-editorial mt-4 text-4xl font-bold leading-tight text-[#29231F] sm:text-5xl">
              {recipe.title}
            </h1>

            <div className="mt-4 flex flex-wrap gap-4 text-xs text-[#5F544D]">
              <span className="inline-flex items-center gap-1.5">
                <User className="h-3.5 w-3.5 text-[#A65D3F]" />
                {recipe.cook_name || 'Family Kitchen'}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Globe2 className="h-3.5 w-3.5 text-[#A65D3F]" />
                {recipe.language}
                {recipe.cuisine ? ` · ${recipe.cuisine}` : ''}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-[#A65D3F]" />
                Cook: {recipe.cook_time || 'By sensory cues'}
              </span>
            </div>

            {recipe.description && (
              <p className="mt-4 text-sm leading-relaxed text-[#5F544D]">{recipe.description}</p>
            )}
          </div>
        </div>
      </div>

      {/* Evidence & Verification Panel */}
      <div className="mt-6">
        <RecipeVerificationPanel
          recipe={recipe}
          cookingEvents={cookingEvents}
          readOnly={sharedMode}
          onVerified={() => setRecipe((prev) => (prev ? { ...prev, is_approved: true } : prev))}
        />
      </div>

      {/* Signature Feature: Synchronized Audio + Visual Timeline */}
      <div className="mt-6">
        <AudioVisualTimeline
          recipe={recipe}
          hideMediaPlayer={sharedMode}
          readOnly={sharedMode}
          focusTimestampSeconds={focusTimestampSeconds}
          onEventsLoaded={(loaded: CookingEvent[]) => setCookingEvents(loaded)}
        />
      </div>

      {/* Main Content: Ingredient Checklist + Wisdom + Transcript */}
      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        {/* Ingredient Checklist */}
        <div className="lg:col-span-5">
          <div className="editorial-card rounded-3xl p-6">
            <h2 className="font-editorial text-3xl font-bold text-[#29231F]">Ingredients</h2>
            <p className="mt-1 text-xs text-[#81766D]">
              Tap any ingredient to check it off while cooking.
            </p>

            <ul className="mt-5 space-y-3">
              {recipe.ingredients.map((ing, idx) => {
                const checked = Boolean(checkedIngredients[idx]);
                const qtyDisplay = [ing.quantity, ing.unit].filter(Boolean).join(' ');
                return (
                  <li key={idx}>
                    <button
                      type="button"
                      onClick={() =>
                        setCheckedIngredients((prev) => ({ ...prev, [idx]: !prev[idx] }))
                      }
                      className={`w-full rounded-2xl border p-3.5 text-left transition ${
                        checked
                          ? 'border-[#D9B99B]/40 bg-[#FAF7F0]/50 opacity-65'
                          : 'border-[#D9B99B]/70 bg-[#FAF7F0] hover:border-[#A65D3F]'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <span
                          className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${
                            checked
                              ? 'border-[#A65D3F] bg-[#A65D3F] text-white'
                              : 'border-[#D9B99B] bg-white'
                          }`}
                        >
                          {checked && <Check className="h-3.5 w-3.5" />}
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-baseline justify-between gap-2">
                            <span
                              className={`text-sm font-semibold ${
                                checked ? 'line-through text-[#81766D]' : 'text-[#29231F]'
                              }`}
                            >
                              {ing.name}
                            </span>
                            <span className="font-mono text-xs font-medium text-[#A65D3F]">
                              {qtyDisplay || 'Not specified'}
                            </span>
                          </div>
                          {ing.preparation_note && (
                            <p className="mt-1 text-xs text-[#5F544D]">{ing.preparation_note}</p>
                          )}
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            <QuantityStatusBadge status={ing.status} />
                            <SourceBadge source={ing.source} />
                          </div>
                        </div>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>

        {/* Family Recipe Memory, Uncertainty Notes & Transcript */}
        <div className="space-y-6 lg:col-span-7">
          <FamilyMemoryCard recipeId={recipe.id} readOnly={sharedMode} />

          {(recipe.uncertainties.length > 0 || recipe.warnings.length > 0) && (
            <div className="rounded-3xl border border-amber-300/75 bg-[#FBF6EB] p-5">
              <div className="flex items-center gap-2 text-sm font-bold text-[#8C4A30]">
                <AlertTriangle className="h-4 w-4" />
                Confidence &amp; Uncertainty Notes
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-[#5F544D]">
                {recipe.uncertainties.map((u, idx) => (
                  <li key={`u-${idx}`}>{u}</li>
                ))}
                {recipe.warnings.map((w, idx) => (
                  <li key={`w-${idx}`}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <TranscriptViewer
            recipeId={recipe.id}
            language={recipe.language}
            transcript={recipe.transcript}
            translation={recipe.translation}
            onTranslate={handleTranslate}
            translating={translating}
            hideTranslateAction={sharedMode}
            onSelectSegment={(seg: { start_seconds?: number | null; start_time?: string | null }) => {
              const raw =
                seg.start_seconds ??
                (seg.start_time ? Number.parseFloat(String(seg.start_time).replace(/s$/i, '')) : null);
              if (raw !== null && Number.isFinite(raw)) {
                setFocusTimestampSeconds(raw);
              }
            }}
          />
        </div>
      </div>

      <ShareModal
        open={Boolean(shareUrl)}
        recipeTitle={recipe.title}
        shareUrl={shareUrl || ''}
        onClose={() => setShareUrl(null)}
      />

      <ConfirmModal
        open={confirmDeleteOpen}
        title="Delete This Recipe?"
        description={`This will permanently remove "${recipe.title}" from your family recipe book.`}
        confirmLabel="Delete Recipe"
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setConfirmDeleteOpen(false)}
      />
    </div>
  );
}

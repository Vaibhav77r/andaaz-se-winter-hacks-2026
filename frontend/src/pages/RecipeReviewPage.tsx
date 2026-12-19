import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Download,
  Languages,
  Plus,
  Save,
  Share2,
  Sparkles,
  Trash2,
} from 'lucide-react';
import {
  downloadRecipePdf,
  fetchRecipe,
  getApiErrorMessage,
  shareRecipe,
  translateRecipe,
  updateRecipe,
} from '../api/client';
import { ConfidenceBadge, QuantityStatusBadge } from '../components/ConfidenceBadge';
import { ShareModal } from '../components/ShareModal';
import { useToast } from '../context/ToastContext';
import type {
  ActionVisibility,
  CookingStep,
  GestureType,
  Ingredient,
  QuantityStatus,
  Recipe,
} from '../types/recipe';

export function RecipeReviewPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [shareUrl, setShareUrl] = useState<string | null>(null);

  // Editable state
  const [title, setTitle] = useState('');
  const [cookName, setCookName] = useState('');
  const [language, setLanguage] = useState('Hindi');
  const [cuisine, setCuisine] = useState('');
  const [prepTime, setPrepTime] = useState('');
  const [cookTime, setCookTime] = useState('');
  const [servings, setServings] = useState('');
  const [description, setDescription] = useState('');
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [steps, setSteps] = useState<CookingStep[]>([]);
  const [familyTips, setFamilyTips] = useState<string[]>([]);
  const [uncertainties, setUncertainties] = useState<string[]>([]);
  const [transcript, setTranscript] = useState('');
  const [translation, setTranslation] = useState('');

  useEffect(() => {
    if (!id) return;
    let active = true;
    fetchRecipe(id)
      .then((data) => {
        if (!active) return;
        setRecipe(data);
        setTitle(data.title);
        setCookName(data.cook_name ?? '');
        setLanguage(data.language);
        setCuisine(data.cuisine ?? '');
        setPrepTime(data.prep_time ?? '');
        setCookTime(data.cook_time ?? '');
        setServings(data.servings ?? '');
        setDescription(data.description ?? '');
        setIngredients(data.ingredients);
        setSteps(data.steps);
        setFamilyTips(data.family_tips);
        setUncertainties(data.uncertainties);
        setTranscript(data.transcript);
        setTranslation(data.translation ?? '');
      })
      .catch((err) => {
        if (active) showToast('Failed to Load Recipe', 'error', getApiErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id, showToast]);

  const handleSave = async (approve: boolean) => {
    if (!id) return;
    setSaving(true);
    try {
      const updated = await updateRecipe(id, {
        title: title.trim() || 'Untitled Family Recipe',
        cook_name: cookName.trim() || null,
        language,
        cuisine: cuisine.trim() || null,
        prep_time: prepTime.trim() || null,
        cook_time: cookTime.trim() || null,
        servings: servings.trim() || null,
        description: description.trim() || null,
        ingredients: ingredients.filter((i) => i.name.trim()),
        steps: steps
          .filter((s) => s.instruction.trim())
          .map((s, idx) => ({ ...s, step_number: idx + 1 })),
        family_tips: familyTips.map((t) => t.trim()).filter(Boolean),
        uncertainties: uncertainties.map((u) => u.trim()).filter(Boolean),
        transcript,
        translation: translation.trim() || null,
        is_approved: approve,
      });
      setRecipe(updated);
      showToast(
        approve ? 'Recipe Approved & Saved' : 'Draft Saved',
        'success',
        approve
          ? 'This recipe is now marked verified in your digital cookbook.'
          : 'Your edits have been saved.'
      );
      if (approve) {
        navigate(`/recipes/${id}`);
      }
    } catch (err) {
      showToast('Save Failed', 'error', getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleTranslate = async () => {
    if (!id) return;
    setTranslating(true);
    try {
      const updated = await translateRecipe(id, 'English');
      setTranslation(updated.translation ?? '');
      setRecipe(updated);
      showToast('Translation Ready', 'success', 'English translation generated.');
    } catch (err) {
      showToast('Translation Failed', 'error', getApiErrorMessage(err));
    } finally {
      setTranslating(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!id) return;
    setExportingPdf(true);
    try {
      await downloadRecipePdf(id, title || 'andaaz_se_recipe');
      showToast('PDF Exported', 'success', 'Cookbook card downloaded.');
    } catch (err) {
      showToast('PDF Failed', 'error', getApiErrorMessage(err));
    } finally {
      setExportingPdf(false);
    }
  };

  const handleShare = async () => {
    if (!id) return;
    try {
      const res = await shareRecipe(id);
      setShareUrl(`${window.location.origin}${res.share_path}`);
    } catch (err) {
      showToast('Share Failed', 'error', getApiErrorMessage(err));
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12 text-center text-sm text-[#81766D]">
        Loading generated recipe editor...
      </div>
    );
  }

  if (!recipe) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <h1 className="font-editorial text-3xl font-bold">Recipe Not Found</h1>
        <Link to="/explore" className="mt-4 inline-block text-sm font-semibold text-[#A65D3F]">
          Return to Cookbook
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Top Header & Actions */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-[#F3ECE1] px-3 py-1 text-xs font-semibold text-[#7B432B]">
              {recipe.source_mode === 'live' ? 'LIVE AWS EXTRACTION' : recipe.confidence_summary.workflow ? 'LOCAL STRANDS WORKFLOW' : 'DEMO MODE EXTRACTION'}
            </span>
            <ConfidenceBadge confidence={recipe.confidence_summary.overall_confidence} />
            {recipe.is_approved && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-900">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Approved
              </span>
            )}
          </div>
          <h1 className="font-editorial mt-3 text-4xl font-bold text-[#29231F]">
            Review &amp; Refine Generated Recipe
          </h1>
          <p className="mt-1 text-sm text-[#5F544D]">
            Confirm unmeasured quantities, polish regional instructions, and approve for your family cookbook.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to={`/recipes/${recipe.id}`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3.5 py-2 text-xs font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
          >
            <BookOpen className="h-3.5 w-3.5" />
            Reading View
          </Link>
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={exportingPdf}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3.5 py-2 text-xs font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
          >
            <Download className="h-3.5 w-3.5 text-[#A65D3F]" />
            {exportingPdf ? 'Exporting...' : 'Download PDF'}
          </button>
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
            onClick={() => handleSave(false)}
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#A65D3F] bg-white px-4 py-2 text-xs font-semibold text-[#A65D3F] hover:bg-[#FAF7F0]"
          >
            <Save className="h-3.5 w-3.5" />
            Save Draft
          </button>
          <button
            type="button"
            onClick={() => handleSave(true)}
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#A65D3F] px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-[#8C4A30]"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : 'Approve & Save Recipe'}
          </button>
        </div>
      </div>

      {/* Warnings & Uncertainties Banner */}
      {(recipe.warnings.length > 0 || uncertainties.length > 0) && (
        <div className="mt-6 rounded-3xl border border-amber-300/80 bg-[#FBF6EB] p-5">
          <div className="flex items-center gap-2 text-sm font-bold text-[#8C4A30]">
            <AlertTriangle className="h-4 w-4" />
            AI Transparency &amp; Items Needing Confirmation
          </div>
          {recipe.warnings.length > 0 && (
            <ul className="mt-2.5 list-disc space-y-1 pl-5 text-xs text-[#5F544D]">
              {recipe.warnings.map((w, idx) => (
                <li key={`w-${idx}`}>{w}</li>
              ))}
            </ul>
          )}
          {uncertainties.length > 0 && (
            <ul className="mt-2.5 space-y-1.5 text-xs text-[#5F544D]">
              {uncertainties.map((u, idx) => (
                <li
                  key={`u-${idx}`}
                  className="flex items-center justify-between gap-3 rounded-xl bg-white/75 px-3 py-1.5"
                >
                  <span>{u}</span>
                  <button
                    type="button"
                    onClick={() =>
                      setUncertainties((prev) => prev.filter((_, itemIdx) => itemIdx !== idx))
                    }
                    className="shrink-0 rounded-lg border border-[#D9B99B] bg-white px-2 py-0.5 text-[11px] font-semibold text-[#A65D3F] hover:bg-[#FAF7F0]"
                  >
                    Mark Resolved
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        {/* Left Column: Metadata + Cover + Transcript */}
        <div className="space-y-6 lg:col-span-5">
          <div className="editorial-card overflow-hidden rounded-3xl p-4">
            <img
              src={recipe.cover_image_url || '/images/hero-kitchen.jpg'}
              alt={title}
              className="h-52 w-full rounded-2xl object-cover"
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).src = '/images/hero-kitchen.jpg';
              }}
            />

            <div className="mt-4 space-y-3.5">
              <div>
                <label className="text-xs font-semibold text-[#81766D]">Recipe Title</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm font-semibold outline-none focus:border-[#A65D3F] focus:bg-white"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold text-[#81766D]">Cook&apos;s Name</label>
                  <input
                    type="text"
                    value={cookName}
                    onChange={(e) => setCookName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#81766D]">Language</label>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                  >
                    <option value="Hindi">Hindi</option>
                    <option value="Marathi">Marathi</option>
                    <option value="English">English</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold text-[#81766D]">Cuisine / Region</label>
                  <input
                    type="text"
                    value={cuisine}
                    onChange={(e) => setCuisine(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#81766D]">Servings</label>
                  <input
                    type="text"
                    value={servings}
                    onChange={(e) => setServings(e.target.value)}
                    placeholder="Not specified"
                    className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold text-[#81766D]">Prep Time</label>
                  <input
                    type="text"
                    value={prepTime}
                    onChange={(e) => setPrepTime(e.target.value)}
                    placeholder="Needs confirmation"
                    className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#81766D]">Cook Time</label>
                  <input
                    type="text"
                    value={cookTime}
                    onChange={(e) => setCookTime(e.target.value)}
                    placeholder="Needs confirmation"
                    className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold text-[#81766D]">Description</label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2 text-sm outline-none focus:border-[#A65D3F]"
                />
              </div>
            </div>
          </div>

          {/* Transcript & Translation */}
          <div className="editorial-card rounded-3xl p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
                Transcript &amp; Translation
              </h2>
              <button
                type="button"
                onClick={handleTranslate}
                disabled={translating}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#F3ECE1] px-3 py-1.5 text-xs font-semibold text-[#7B432B] hover:bg-[#E7C7A5]"
              >
                <Languages className="h-3.5 w-3.5 text-[#A65D3F]" />
                {translating ? 'Translating...' : 'Translate to English'}
              </button>
            </div>

            <label className="mt-3 block text-xs font-semibold text-[#81766D]">
              Original Spoken Transcript ({language})
            </label>
            <textarea
              rows={4}
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 p-3 text-xs leading-relaxed outline-none focus:border-[#A65D3F]"
            />

            <label className="mt-3 block text-xs font-semibold text-[#81766D]">
              English Translation
            </label>
            <textarea
              rows={4}
              value={translation}
              onChange={(e) => setTranslation(e.target.value)}
              placeholder="Click 'Translate to English' to generate an English translation..."
              className="mt-1 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 p-3 text-xs leading-relaxed outline-none focus:border-[#A65D3F]"
            />
          </div>
        </div>

        {/* Right Column: Ingredients, Steps, Family Tips */}
        <div className="space-y-6 lg:col-span-7">
          {/* Editable Ingredients */}
          <div className="editorial-card rounded-3xl p-6">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
                  Ingredients &amp; Quantities
                </h2>
                <p className="text-xs text-[#81766D]">
                  Confirm unmeasured &ldquo;andaaz se&rdquo; amounts or keep them transparently labeled.
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  setIngredients((prev) => [
                    ...prev,
                    {
                      name: '',
                      quantity: null,
                      unit: null,
                      preparation_note: null,
                      confidence: 'high',
                      source: 'user',
                      status: 'needs_confirmation',
                    },
                  ])
                }
                className="inline-flex items-center gap-1 rounded-xl border border-[#D9B99B] bg-[#FAF7F0] px-3 py-1.5 text-xs font-semibold text-[#29231F] hover:bg-[#F3ECE1]"
              >
                <Plus className="h-3.5 w-3.5 text-[#A65D3F]" />
                Add Ingredient
              </button>
            </div>

            <div className="mt-4 space-y-3">
              {ingredients.map((ing, idx) => (
                <div
                  key={idx}
                  className="rounded-2xl border border-[#D9B99B]/60 bg-[#FAF7F0]/55 p-3.5"
                >
                  <div className="grid gap-2.5 sm:grid-cols-12">
                    <div className="sm:col-span-7">
                      <input
                        type="text"
                        aria-label={`Ingredient ${idx + 1} name`}
                        value={ing.name}
                        onChange={(e) => {
                          const next = [...ingredients];
                          next[idx] = { ...ing, name: e.target.value };
                          setIngredients(next);
                        }}
                        placeholder="Ingredient name"
                        className="w-full rounded-xl border border-[#D9B99B] bg-white px-3 py-1.5 text-sm font-medium outline-none focus:border-[#A65D3F]"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <input
                        type="text"
                        aria-label={`Ingredient ${idx + 1} quantity`}
                        value={ing.quantity ?? ''}
                        onChange={(e) => {
                          const val = e.target.value;
                          const next = [...ingredients];
                          next[idx] = {
                            ...ing,
                            quantity: val || null,
                            status: val && ing.status === 'not_specified' ? 'explicitly_mentioned' : ing.status,
                          };
                          setIngredients(next);
                        }}
                        placeholder="Qty"
                        className="w-full rounded-xl border border-[#D9B99B] bg-white px-2.5 py-1.5 text-sm outline-none focus:border-[#A65D3F]"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <input
                        type="text"
                        aria-label={`Ingredient ${idx + 1} unit`}
                        value={ing.unit ?? ''}
                        onChange={(e) => {
                          const next = [...ingredients];
                          next[idx] = { ...ing, unit: e.target.value || null };
                          setIngredients(next);
                        }}
                        placeholder="Unit"
                        className="w-full rounded-xl border border-[#D9B99B] bg-white px-2.5 py-1.5 text-sm outline-none focus:border-[#A65D3F]"
                      />
                    </div>
                    <div className="flex items-center justify-end sm:col-span-1">
                      <button
                        type="button"
                        aria-label={`Remove ingredient ${idx + 1}`}
                        onClick={() =>
                          setIngredients((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="rounded-lg p-1.5 text-[#8E3524] hover:bg-[#FDF0ED]"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                    <input
                      type="text"
                      value={ing.preparation_note ?? ''}
                      onChange={(e) => {
                        const next = [...ingredients];
                        next[idx] = { ...ing, preparation_note: e.target.value || null };
                        setIngredients(next);
                      }}
                      placeholder="Preparation note (e.g., finely grated, crushed)"
                      className="min-w-[180px] flex-1 rounded-lg border border-transparent bg-transparent px-2 py-1 text-xs text-[#5F544D] outline-none hover:border-[#D9B99B] focus:border-[#A65D3F] focus:bg-white"
                    />
                    <div className="flex items-center gap-2">
                      <select
                        aria-label={`Ingredient ${idx + 1} status`}
                        value={ing.status}
                        onChange={(e) => {
                          const next = [...ingredients];
                          next[idx] = { ...ing, status: e.target.value as QuantityStatus };
                          setIngredients(next);
                        }}
                        className="rounded-xl border border-[#D9B99B] bg-white px-2.5 py-1 text-xs whitespace-nowrap outline-none focus:border-[#A65D3F]"
                      >
                        <option value="explicitly_mentioned">Explicitly mentioned</option>
                        <option value="ai_estimated">AI-estimated</option>
                        <option value="not_specified">Not specified</option>
                        <option value="needs_confirmation">Needs confirmation</option>
                      </select>
                      <QuantityStatusBadge status={ing.status} />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Editable Cooking Steps */}
          <div className="editorial-card rounded-3xl p-6">
            <div className="flex items-center justify-between">
              <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
                Step-by-Step Cooking Instructions
              </h2>
              <button
                type="button"
                onClick={() =>
                  setSteps((prev) => [
                    ...prev,
                    {
                      step_number: prev.length + 1,
                      instruction: '',
                      stage: 'Cooking Step',
                      visual_cue: null,
                      timestamp: null,
                      confidence: 'high',
                    },
                  ])
                }
                className="inline-flex items-center gap-1 rounded-xl border border-[#D9B99B] bg-[#FAF7F0] px-3 py-1.5 text-xs font-semibold text-[#29231F] hover:bg-[#F3ECE1]"
              >
                <Plus className="h-3.5 w-3.5 text-[#A65D3F]" />
                Add Step
              </button>
            </div>

            <div className="mt-4 space-y-3.5">
              {steps.map((step, idx) => (
                <div
                  key={idx}
                  className="rounded-2xl border border-[#D9B99B]/60 bg-[#FAF7F0]/55 p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-[#A65D3F]">
                      STEP {idx + 1}
                    </span>
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={step.stage ?? ''}
                        onChange={(e) => {
                          const next = [...steps];
                          next[idx] = { ...step, stage: e.target.value || null };
                          setSteps(next);
                        }}
                        placeholder="Stage"
                        className="w-32 rounded-lg border border-[#D9B99B] bg-white px-2.5 py-1 text-xs outline-none"
                      />
                      <button
                        type="button"
                        aria-label={`Remove step ${idx + 1}`}
                        onClick={() => setSteps((prev) => prev.filter((_, i) => i !== idx))}
                        className="rounded-lg p-1 text-[#8E3524] hover:bg-[#FDF0ED]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <textarea
                    rows={2}
                    value={step.instruction}
                    onChange={(e) => {
                      const next = [...steps];
                      next[idx] = { ...step, instruction: e.target.value };
                      setSteps(next);
                    }}
                    className="mt-2 w-full rounded-xl border border-[#D9B99B] bg-white p-2.5 text-sm outline-none focus:border-[#A65D3F]"
                  />
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    <input
                      type="text"
                      value={step.spoken_instruction ?? ''}
                      onChange={(e) => {
                        const next = [...steps];
                        next[idx] = { ...step, spoken_instruction: e.target.value || null };
                        setSteps(next);
                      }}
                      placeholder="Spoken quote (original language)"
                      className="w-full rounded-xl border border-[#D9B99B]/70 bg-white/80 px-3 py-1.5 text-xs text-[#5F544D] outline-none focus:border-[#A65D3F]"
                    />
                    <input
                      type="text"
                      value={step.detected_action ?? ''}
                      onChange={(e) => {
                        const next = [...steps];
                        next[idx] = { ...step, detected_action: e.target.value || null };
                        setSteps(next);
                      }}
                      placeholder="Detected visual action"
                      className="w-full rounded-xl border border-[#D9B99B]/70 bg-white/80 px-3 py-1.5 text-xs text-[#5F544D] outline-none focus:border-[#A65D3F]"
                    />
                  </div>
                  <div className="mt-2 grid gap-2 sm:grid-cols-3">
                    <select
                      aria-label={`Step ${idx + 1} gesture type`}
                      value={step.gesture_type ?? 'uncertain_or_not_visible'}
                      onChange={(e) => {
                        const next = [...steps];
                        next[idx] = { ...step, gesture_type: e.target.value as GestureType };
                        setSteps(next);
                      }}
                      className="w-full rounded-xl border border-[#D9B99B]/70 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    >
                      <option value="pinching_gesture">Pinching gesture</option>
                      <option value="handful_gesture">Handful gesture</option>
                      <option value="spoon_measurement">Spoon measurement</option>
                      <option value="pouring">Pouring action</option>
                      <option value="stirring">Stirring action</option>
                      <option value="ingredient_addition">Ingredient addition</option>
                      <option value="approximate_hand_measure">Approx. hand movement</option>
                      <option value="uncertain_or_not_visible">Uncertain / Not visible</option>
                    </select>
                    <select
                      aria-label={`Step ${idx + 1} visibility`}
                      value={step.visibility ?? 'uncertain'}
                      onChange={(e) => {
                        const next = [...steps];
                        next[idx] = { ...step, visibility: e.target.value as ActionVisibility };
                        setSteps(next);
                      }}
                      className="w-full rounded-xl border border-[#D9B99B]/70 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-[#A65D3F]"
                    >
                      <option value="clearly_visible">Clearly visible</option>
                      <option value="partially_visible">Partially visible</option>
                      <option value="uncertain">Uncertain</option>
                      <option value="not_visible">Not visible</option>
                    </select>
                    <input
                      type="text"
                      value={step.approximate_quantity ?? ''}
                      onChange={(e) => {
                        const next = [...steps];
                        next[idx] = { ...step, approximate_quantity: e.target.value || null };
                        setSteps(next);
                      }}
                      placeholder="Approx. supported quantity"
                      className="w-full rounded-xl border border-[#D9B99B]/70 bg-white/80 px-3 py-1.5 text-xs text-[#5F544D] outline-none focus:border-[#A65D3F]"
                    />
                  </div>
                  <input
                    type="text"
                    value={step.visual_cue ?? ''}
                    onChange={(e) => {
                      const next = [...steps];
                      next[idx] = { ...step, visual_cue: e.target.value || null };
                      setSteps(next);
                    }}
                    placeholder="Visual cue (e.g., ghee shimmers gently, color deepens)"
                    className="mt-2 w-full rounded-xl border border-[#D9B99B]/70 bg-white/80 px-3 py-1.5 text-xs text-[#5F544D] outline-none focus:border-[#A65D3F]"
                  />
                  <input
                    type="text"
                    value={step.uncertainty_explanation ?? ''}
                    onChange={(e) => {
                      const next = [...steps];
                      next[idx] = { ...step, uncertainty_explanation: e.target.value || null };
                      setSteps(next);
                    }}
                    placeholder="Uncertainty explanation (optional — when gesture or timing is unclear)"
                    className="mt-2 w-full rounded-xl border border-amber-200/80 bg-[#FBF6EB]/70 px-3 py-1.5 text-xs text-[#7B432B] outline-none focus:border-[#A65D3F]"
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Editable Family Tips */}
          <div className="editorial-card rounded-3xl p-6">
            <div className="flex items-center justify-between">
              <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
                Family Tips &amp; Secret Techniques
              </h2>
              <button
                type="button"
                onClick={() => setFamilyTips((prev) => [...prev, ''])}
                className="inline-flex items-center gap-1 rounded-xl border border-[#D9B99B] bg-[#FAF7F0] px-3 py-1.5 text-xs font-semibold text-[#29231F] hover:bg-[#F3ECE1]"
              >
                <Plus className="h-3.5 w-3.5 text-[#A65D3F]" />
                Add Tip
              </button>
            </div>
            <div className="mt-4 space-y-2.5">
              {familyTips.map((tip, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    value={tip}
                    onChange={(e) => {
                      const next = [...familyTips];
                      next[idx] = e.target.value;
                      setFamilyTips(next);
                    }}
                    placeholder="Enter family secret or sensory check..."
                    className="flex-1 rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3.5 py-2 text-sm outline-none focus:border-[#A65D3F] focus:bg-white"
                  />
                  <button
                    type="button"
                    aria-label={`Remove tip ${idx + 1}`}
                    onClick={() => setFamilyTips((prev) => prev.filter((_, i) => i !== idx))}
                    className="rounded-lg p-2 text-[#8E3524] hover:bg-[#FDF0ED]"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <ShareModal
        open={Boolean(shareUrl)}
        recipeTitle={title}
        shareUrl={shareUrl || ''}
        onClose={() => setShareUrl(null)}
      />
    </div>
  );
}

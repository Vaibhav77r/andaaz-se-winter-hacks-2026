import { useEffect, useState } from 'react';
import { Edit3, HeartHandshake, Save, Sparkles, X } from 'lucide-react';
import { fetchFamilyMemory, getApiErrorMessage, saveFamilyMemory } from '../api/client';
import { useToast } from '../context/ToastContext';

export function FamilyMemoryCard({ recipeId, readOnly = false }) {
  const { showToast } = useToast();
  const [memory, setMemory] = useState(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);

  const [storyTitle, setStoryTitle] = useState('');
  const [familyStory, setFamilyStory] = useState('');
  const [regionalTradition, setRegionalTradition] = useState('');
  const [techniquesText, setTechniquesText] = useState('');
  const [secretsText, setSecretsText] = useState('');
  const [tipsText, setTipsText] = useState('');

  useEffect(() => {
    let active = true;
    if (!recipeId) return;
    fetchFamilyMemory(recipeId)
      .then((data) => {
        if (!active) return;
        setMemory(data);
        setStoryTitle(data.story_title || '');
        setFamilyStory(data.family_story || '');
        setRegionalTradition(data.regional_tradition || '');
        setTechniquesText((data.special_techniques || []).join('\n'));
        setSecretsText((data.secret_ingredients || []).join('\n'));
        setTipsText((data.personal_tips || []).join('\n'));
      })
      .catch(() => {
        // Leave null silently if unavailable in unit mock
      });
    return () => {
      active = false;
    };
  }, [recipeId]);

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await saveFamilyMemory(recipeId, {
        story_title: storyTitle.trim() || null,
        family_story: familyStory.trim() || null,
        regional_tradition: regionalTradition.trim() || null,
        special_techniques: techniquesText
          .split('\n')
          .map((l) => l.trim())
          .filter(Boolean),
        secret_ingredients: secretsText
          .split('\n')
          .map((l) => l.trim())
          .filter(Boolean),
        personal_tips: tipsText
          .split('\n')
          .map((l) => l.trim())
          .filter(Boolean),
      });
      setMemory(updated);
      setEditing(false);
      showToast('Family Recipe Memory Saved', 'success');
    } catch (err) {
      showToast('Failed to Save Memory', 'error', getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (!memory) {
    return null;
  }

  return (
    <section className="parchment-panel rounded-3xl p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
            <HeartHandshake className="h-3.5 w-3.5" />
            Family Recipe Memory
          </span>
          <h2 className="font-editorial mt-1 text-2xl font-bold text-[#29231F]">
            {memory.story_title || "Family's Special Touch"}
          </h2>
          {memory.regional_tradition && (
            <p className="text-xs text-[#81766D]">{memory.regional_tradition}</p>
          )}
        </div>

        {!readOnly && !editing && (
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3 py-1.5 text-xs font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
          >
            <Edit3 className="h-3.5 w-3.5 text-[#A65D3F]" />
            Edit Memory
          </button>
        )}
      </div>

      {editing ? (
        <div className="mt-4 space-y-3 rounded-2xl border border-[#D9B99B] bg-white p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="text"
              value={storyTitle}
              onChange={(e) => setStoryTitle(e.target.value)}
              placeholder="Story title (e.g., Grandmother's Special Touch)"
              className="rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3 py-2 text-xs outline-none focus:border-[#A65D3F]"
            />
            <input
              type="text"
              value={regionalTradition}
              onChange={(e) => setRegionalTradition(e.target.value)}
              placeholder="Regional food tradition"
              className="rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3 py-2 text-xs outline-none focus:border-[#A65D3F]"
            />
          </div>
          <textarea
            rows={3}
            value={familyStory}
            onChange={(e) => setFamilyStory(e.target.value)}
            placeholder="Family story, memory, or why this dish matters..."
            className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 p-3 text-xs outline-none focus:border-[#A65D3F]"
          />
          <textarea
            rows={2}
            value={techniquesText}
            onChange={(e) => setTechniquesText(e.target.value)}
            placeholder="Special cooking techniques (one per line)"
            className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 p-3 text-xs outline-none focus:border-[#A65D3F]"
          />
          <textarea
            rows={2}
            value={secretsText}
            onChange={(e) => setSecretsText(e.target.value)}
            placeholder="Secret ingredients (one per line)"
            className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 p-3 text-xs outline-none focus:border-[#A65D3F]"
          />
          <textarea
            rows={2}
            value={tipsText}
            onChange={(e) => setTipsText(e.target.value)}
            placeholder="Personal kitchen tips (one per line)"
            className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 p-3 text-xs outline-none focus:border-[#A65D3F]"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="inline-flex items-center gap-1 rounded-xl border border-[#D9B99B] bg-white px-3 py-1.5 text-xs font-semibold"
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="inline-flex items-center gap-1 rounded-xl bg-[#A65D3F] px-4 py-1.5 text-xs font-semibold text-white"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? 'Saving...' : 'Save Family Memory'}
            </button>
          </div>
        </div>
      ) : (
        <div className="mt-3 space-y-4">
          {memory.family_story && (
            <blockquote className="rounded-2xl border-l-4 border-[#A65D3F] bg-white/85 px-4 py-3 text-sm italic leading-relaxed text-[#29231F]">
              &ldquo;{memory.family_story}&rdquo;
            </blockquote>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            {memory.special_techniques?.length > 0 && (
              <div className="rounded-2xl bg-white/80 p-3.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[#A65D3F]">
                  Special Techniques
                </p>
                <ul className="mt-2 space-y-1 text-xs text-[#29231F]">
                  {memory.special_techniques.map((t, i) => (
                    <li key={i}>• {t}</li>
                  ))}
                </ul>
              </div>
            )}

            {memory.secret_ingredients?.length > 0 && (
              <div className="rounded-2xl bg-white/80 p-3.5">
                <p className="inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider text-[#A65D3F]">
                  <Sparkles className="h-3 w-3" />
                  Secret Touches
                </p>
                <ul className="mt-2 space-y-1 text-xs text-[#29231F]">
                  {memory.secret_ingredients.map((s, i) => (
                    <li key={i}>• {s}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {memory.personal_tips?.length > 0 && (
            <div className="rounded-2xl bg-white/80 p-3.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#7B432B]">
                Family Tips
              </p>
              <ul className="mt-2 space-y-1 text-xs text-[#29231F]">
                {memory.personal_tips.map((tip, i) => (
                  <li key={i}>• {tip}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export default FamilyMemoryCard;

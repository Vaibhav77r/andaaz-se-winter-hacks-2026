import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpenCheck, PlusCircle, Search, SlidersHorizontal, X } from 'lucide-react';
import { deleteRecipe, fetchRecipes, getApiErrorMessage } from '../api/client';
import { ConfirmModal } from '../components/ConfirmModal';
import { RecipeCard } from '../components/RecipeCard';
import { RecipeCardSkeleton } from '../components/Skeletons';
import { useToast } from '../context/ToastContext';
import type { Recipe } from '../types/recipe';

export function ExploreRecipesPage() {
  const { showToast } = useToast();
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [loading, setLoading] = useState(true);

  const [searchQuery, setSearchQuery] = useState('');
  const [languageFilter, setLanguageFilter] = useState('All');
  const [cuisineFilter, setCuisineFilter] = useState('All');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [onlyUserSaved, setOnlyUserSaved] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<Recipe | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadRecipes = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchRecipes({
        q: searchQuery || undefined,
        language: languageFilter !== 'All' ? languageFilter : undefined,
        cuisine: cuisineFilter !== 'All' ? cuisineFilter : undefined,
        category: categoryFilter !== 'All' ? categoryFilter : undefined,
        only_user_saved: onlyUserSaved,
      });
      setRecipes(data);
    } catch (err) {
      showToast('Failed to Load Cookbook', 'error', getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, cuisineFilter, languageFilter, onlyUserSaved, searchQuery, showToast]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadRecipes();
    }, 180);
    return () => window.clearTimeout(timer);
  }, [loadRecipes]);

  const cuisineOptions = useMemo(() => {
    const set = new Set<string>(['North Indian', 'Maharashtrian', 'Pan-Indian Home Kitchen']);
    recipes.forEach((r) => {
      if (r.cuisine) set.add(r.cuisine);
    });
    return ['All', ...Array.from(set)];
  }, [recipes]);

  const categoryOptions = useMemo(() => {
    const set = new Set<string>([
      'Traditional Dessert',
      'Festive Flatbread',
      'Everyday Comfort',
      'Home Recipe',
    ]);
    recipes.forEach((r) => {
      if (r.category) set.add(r.category);
    });
    return ['All', ...Array.from(set)];
  }, [recipes]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteRecipe(deleteTarget.id);
      showToast('Recipe Deleted', 'info', `Removed "${deleteTarget.title}" from the cookbook.`);
      setDeleteTarget(null);
      await loadRecipes();
    } catch (err) {
      showToast('Delete Failed', 'error', getApiErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
            Digital Family Recipe Book
          </span>
          <h1 className="font-editorial mt-2 text-4xl font-bold text-[#29231F] sm:text-5xl">
            Explore Preserved Recipes
          </h1>
          <p className="mt-2 text-sm text-[#5F544D]">
            Browse family uploads alongside clearly labeled demonstration recipes across languages and regions.
          </p>
        </div>

        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-2xl bg-[#A65D3F] px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-[#8C4A30]"
        >
          <PlusCircle className="h-4 w-4" />
          Preserve New Recipe
        </Link>
      </div>

      {/* Filter Bar */}
      <div className="editorial-card mt-8 rounded-3xl p-4 sm:p-5">
        <div className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-[#81766D]" />
            <input
              type="text"
              aria-label="Search recipes"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search dish, cook's name, or ingredient..."
              className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 py-2.5 pl-10 pr-8 text-sm outline-none focus:border-[#A65D3F] focus:bg-white"
            />
            {searchQuery && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => setSearchQuery('')}
                className="absolute right-2.5 top-2.5 rounded-lg p-1 text-[#81766D] hover:text-[#29231F]"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div className="md:col-span-3">
            <select
              aria-label="Filter by language"
              value={languageFilter}
              onChange={(e) => setLanguageFilter(e.target.value)}
              className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3.5 py-2.5 text-sm outline-none focus:border-[#A65D3F]"
            >
              <option value="All">All Languages</option>
              <option value="Hindi">Hindi</option>
              <option value="Marathi">Marathi</option>
              <option value="English">English</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <select
              aria-label="Filter by cuisine"
              value={cuisineFilter}
              onChange={(e) => setCuisineFilter(e.target.value)}
              className="w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3.5 py-2.5 text-sm outline-none focus:border-[#A65D3F]"
            >
              {cuisineOptions.map((c) => (
                <option key={c} value={c}>
                  {c === 'All' ? 'All Cuisines' : c}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center md:col-span-2">
            <label className="flex w-full cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/60 px-3 py-2.5 text-xs font-semibold text-[#29231F]">
              <input
                type="checkbox"
                checked={onlyUserSaved}
                onChange={(e) => setOnlyUserSaved(e.target.checked)}
                className="accent-[#A65D3F]"
              />
              Uploads Only
            </label>
          </div>
        </div>

        {/* Category Filter Pills */}
        <div className="mt-3.5 flex flex-wrap items-center gap-2 border-t border-[#D9B99B]/40 pt-3.5">
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#81766D]">
            Categories:
          </span>
          {categoryOptions.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                categoryFilter === cat
                  ? 'bg-[#A65D3F] text-white'
                  : 'bg-[#FAF7F0] text-[#5F544D] ring-1 ring-[#D9B99B]/60 hover:bg-[#F3ECE1]'
              }`}
            >
              {cat === 'All' ? 'All Categories' : cat}
            </button>
          ))}
        </div>
      </div>

      {/* Results Grid */}
      <div className="mt-8">
        {loading ? (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((k) => (
              <RecipeCardSkeleton key={k} />
            ))}
          </div>
        ) : recipes.length === 0 ? (
          <div className="editorial-card rounded-3xl p-12 text-center">
            <BookOpenCheck className="mx-auto h-10 w-10 text-[#D9B99B]" />
            <h2 className="font-editorial mt-3 text-3xl font-bold text-[#29231F]">
              No Recipes Match These Filters
            </h2>
            <p className="mt-2 text-sm text-[#81766D]">
              Try clearing your search or preserve a new family cooking recording.
            </p>
            <div className="mt-6 flex justify-center gap-3">
              <button
                type="button"
                onClick={() => {
                  setSearchQuery('');
                  setLanguageFilter('All');
                  setCuisineFilter('All');
                  setCategoryFilter('All');
                  setOnlyUserSaved(false);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-4 py-2 text-sm font-semibold"
              >
                <SlidersHorizontal className="h-4 w-4 text-[#A65D3F]" />
                Reset Filters
              </button>
              <Link
                to="/upload"
                className="rounded-xl bg-[#A65D3F] px-5 py-2 text-sm font-semibold text-white"
              >
                Upload Recipe
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {recipes.map((recipe) => (
              <RecipeCard
                key={recipe.id}
                recipe={recipe}
                onDeleteRequest={(item) => setDeleteTarget(item)}
              />
            ))}
          </div>
        )}
      </div>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Preserved Recipe?"
        description={`Are you sure you want to permanently remove "${deleteTarget?.title}" and its private processing artifacts?`}
        confirmLabel="Delete Recipe"
        busy={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

import { Link } from 'react-router-dom';
import { BookOpen, CheckCircle2, Edit3, Globe2, Trash2, User } from 'lucide-react';
import type { Recipe } from '../types/recipe';

interface RecipeCardProps {
  recipe: Recipe;
  onDeleteRequest?: (recipe: Recipe) => void;
}

export function RecipeCard({ recipe, onDeleteRequest }: RecipeCardProps) {
  const coverSrc = recipe.cover_image_url || '/images/hero-kitchen.jpg';

  return (
    <article className="editorial-card group flex flex-col overflow-hidden rounded-3xl transition-all duration-300 hover:-translate-y-1 hover:shadow-xl">
      <Link to={recipe.confidence_summary.workflow ? `/studio/${recipe.id}` : `/recipes/${recipe.id}`} className="relative block h-52 overflow-hidden bg-[#EFE6D8]">
        <img
          src={coverSrc}
          alt={recipe.title}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          onError={(e) => {
            (e.currentTarget as HTMLImageElement).src = '/images/hero-kitchen.jpg';
          }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#29231F]/65 via-transparent to-transparent" />
        <div className="absolute left-3.5 top-3.5 flex flex-wrap gap-1.5">
          {recipe.is_demo ? (
            <span className="rounded-full bg-[#FAF7F0]/95 px-2.5 py-0.5 text-[11px] font-semibold text-[#7B432B] shadow-xs">
              Demo Sample
            </span>
          ) : (
            <span className="rounded-full bg-[#A65D3F] px-2.5 py-0.5 text-[11px] font-semibold text-white shadow-xs">
              Preserved Upload
            </span>
          )}
          {recipe.is_approved && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50/95 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-900 shadow-xs">
              <CheckCircle2 className="h-3 w-3" />
              Approved
            </span>
          )}
        </div>
        <div className="absolute bottom-3 left-3.5 right-3.5 flex items-center justify-between text-xs text-white/95">
          <span className="inline-flex items-center gap-1 rounded-full bg-[#29231F]/65 px-2.5 py-0.5 backdrop-blur-xs">
            <Globe2 className="h-3 w-3 text-[#E7C7A5]" />
            {recipe.language}
          </span>
          {recipe.cuisine && (
            <span className="rounded-full bg-[#29231F]/65 px-2.5 py-0.5 backdrop-blur-xs">
              {recipe.cuisine}
            </span>
          )}
        </div>
      </Link>

      <div className="flex flex-1 flex-col p-5">
        <Link to={recipe.confidence_summary.workflow ? `/studio/${recipe.id}` : `/recipes/${recipe.id}`}>
          <h3 className="font-editorial text-2xl font-bold leading-snug text-[#29231F] transition group-hover:text-[#A65D3F]">
            {recipe.title}
          </h3>
        </Link>

        <div className="mt-1.5 flex items-center gap-1.5 text-xs text-[#81766D]">
          <User className="h-3.5 w-3.5 text-[#A65D3F]" />
          <span>{recipe.cook_name || 'Family Kitchen'}</span>
          <span>·</span>
          <span>{recipe.ingredients.length} ingredients</span>
          <span>·</span>
          <span>{recipe.steps.length} steps</span>
        </div>

        <p className="mt-3 line-clamp-2 flex-1 text-sm leading-relaxed text-[#5F544D]">
          {recipe.description ||
            'Traditional heirloom preparation documented with confidence markers and sensory cues.'}
        </p>

        <div className="mt-5 flex items-center justify-between border-t border-[#D9B99B]/45 pt-4">
          <Link
            to={recipe.confidence_summary.workflow ? `/studio/${recipe.id}` : `/recipes/${recipe.id}`}
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#A65D3F] hover:text-[#8C4A30]"
          >
            <BookOpen className="h-4 w-4" />
            Read Recipe
          </Link>

          <div className="flex items-center gap-1.5">
            <Link
              to={`/recipes/${recipe.id}/review`}
              title="Edit & Review Recipe"
              aria-label={`Edit ${recipe.title}`}
              className="rounded-xl border border-[#D9B99B]/70 bg-[#FAF7F0] p-2 text-[#29231F] transition hover:bg-[#F3ECE1]"
            >
              <Edit3 className="h-3.5 w-3.5" />
            </Link>
            {onDeleteRequest && (
              <button
                type="button"
                title="Delete Recipe"
                aria-label={`Delete ${recipe.title}`}
                onClick={() => onDeleteRequest(recipe)}
                className="rounded-xl border border-[#D9B99B]/70 bg-[#FAF7F0] p-2 text-[#8E3524] transition hover:bg-[#FDF0ED]"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </article>
  );
}

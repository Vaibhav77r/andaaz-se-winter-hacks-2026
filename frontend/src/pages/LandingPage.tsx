import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookHeart,
  Camera,
  CheckCircle2,
  FileText,
  Globe2,
  Mic,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react';
import { fetchRecipes } from '../api/client';
import { RecipeCard } from '../components/RecipeCard';
import { RecipeCardSkeleton } from '../components/Skeletons';
import type { Recipe } from '../types/recipe';

export function LandingPage() {
  const [featured, setFeatured] = useState<Recipe[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetchRecipes()
      .then((data) => {
        if (active) setFeatured(data.slice(0, 3));
      })
      .catch(() => {
        if (active) setFeatured([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div>
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-[#D9B99B]/45 bg-gradient-to-b from-[#FAF7F0] via-[#FAF7F0] to-[#F3ECE1]">
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:px-8 lg:py-20">
          <div className="lg:col-span-6">
            <span className="inline-flex items-center gap-2 rounded-full border border-[#D9B99B] bg-white/80 px-3.5 py-1.5 text-xs font-semibold tracking-wide text-[#A65D3F]">
              <Sparkles className="h-3.5 w-3.5" />
              Winter kitchen · Gajar ka halwa
            </span>

            <h1 className="font-editorial mt-6 text-5xl font-bold leading-[1.05] tracking-tight text-[#29231F] sm:text-6xl">
              Every Family Has a Recipe Worth Remembering.
            </h1>

            <p className="mt-5 max-w-xl text-lg leading-relaxed text-[#5F544D]">
              Record Dadi making gajar ka halwa. Replay the moment she says “thoda sa”, see the pinch between her fingers and save a recipe you can follow next winter.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                to="/studio"
                className="inline-flex items-center gap-2 rounded-2xl bg-[#A65D3F] px-6 py-3.5 text-base font-semibold text-white shadow-md transition hover:bg-[#8C4A30]"
              >
                <Upload className="h-4 w-4" />
                Preserve Your First Recipe
              </Link>
              <Link
                to="/explore"
                className="inline-flex items-center gap-2 rounded-2xl border border-[#D9B99B] bg-white px-6 py-3.5 text-base font-semibold text-[#29231F] transition hover:bg-[#F3ECE1]"
              >
                Explore Recipes
                <ArrowRight className="h-4 w-4 text-[#A65D3F]" />
              </Link>
            </div>

            <div className="mt-8 flex flex-wrap items-center gap-6 text-xs font-medium text-[#81766D]">
              <span className="inline-flex items-center gap-1.5">
                <Globe2 className="h-4 w-4 text-[#A65D3F]" />
                Hindi · Marathi · English
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldAlert className="h-4 w-4 text-[#A65D3F]" />
                Check unclear quantities
              </span>
              <span className="inline-flex items-center gap-1.5">
                <FileText className="h-4 w-4 text-[#A65D3F]" />
                Heirloom PDF Export
              </span>
            </div>
          </div>

          <div className="relative lg:col-span-6">
            <div className="relative overflow-hidden rounded-[2rem] border border-[#D9B99B]/80 bg-white p-2.5 shadow-2xl">
              <img
                src="/images/hero-kitchen.jpg"
                alt="Traditional Indian brass kadhai, fresh grated carrots, ghee, and handwritten recipe notebook"
                className="h-[360px] w-full rounded-[1.5rem] object-cover sm:h-[440px]"
              />
            </div>

            {/* Animated Floating Heirloom Extraction Card */}
            <div className="animate-float-gentle editorial-card mt-4 rounded-2xl p-4 sm:absolute sm:-bottom-6 sm:left-6 sm:mt-0 sm:max-w-xs">
              <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-[#A65D3F]">
                <span>AI Provenance Card</span>
                <span className="rounded-full bg-[#F3ECE1] px-2 py-0.5 text-[#7B432B]">
                  Visual + Audio
                </span>
              </div>
              <p className="font-editorial mt-1.5 text-xl font-bold text-[#29231F]">
                Grandmother&apos;s Gajar Ka Halwa
              </p>
              <div className="mt-2.5 space-y-1.5 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[#5F544D]">Full-Cream Milk · 1/2 litre</span>
                  <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                    Explicitly mentioned
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[#5F544D]">Grated Red Carrots</span>
                  <span className="rounded-full bg-[#F3ECE1] px-2 py-0.5 text-[10px] font-semibold text-[#5F544D]">
                    Not specified
                  </span>
                </div>
                <p className="border-t border-[#D9B99B]/45 pt-1.5 text-[11px] italic text-[#81766D]">
                  &ldquo;Add sugar only after milk thickens, until mixture turns glossy.&rdquo;
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
        <div className="max-w-2xl">
          <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
            How Andaaz Se Works
          </span>
          <h2 className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
            From Kitchen Conversation to Timeless Cookbook
          </h2>
          <p className="mt-3 text-base text-[#81766D]">
            Built around real family kitchens—no rigid measuring cups required while recording.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          <div className="editorial-card rounded-3xl p-6">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
              <Mic className="h-6 w-6" />
            </div>
            <span className="mt-5 block font-mono text-xs font-medium text-[#81766D]">
              STEP 01 · RECORD OR UPLOAD
            </span>
            <h3 className="font-editorial mt-1.5 text-2xl font-bold text-[#29231F]">
              Capture Everyday Cooking
            </h3>
            <p className="mt-2.5 text-sm leading-relaxed text-[#5F544D]">
              Upload family cooking videos (MP4, MOV), voice notes (MP3, WAV, M4A), or kitchen
              photos in Hindi, Marathi, or English.
            </p>
          </div>

          <div className="editorial-card rounded-3xl p-6">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
              <Camera className="h-6 w-6" />
            </div>
            <span className="mt-5 block font-mono text-xs font-medium text-[#81766D]">
              STEP 02 · SPEECH + VISION AI
            </span>
            <h3 className="font-editorial mt-1.5 text-2xl font-bold text-[#29231F]">
              Connect Words & Visual Cues
            </h3>
            <p className="mt-2.5 text-sm leading-relaxed text-[#5F544D]">
              FFmpeg extracts audio and key cooking frames while Amazon Transcribe, Strands Agents,
              and Bedrock align verbal tips with visual stages.
            </p>
          </div>

          <div className="editorial-card rounded-3xl p-6">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
              <BookHeart className="h-6 w-6" />
            </div>
            <span className="mt-5 block font-mono text-xs font-medium text-[#81766D]">
              STEP 03 · REVIEW & ARCHIVE
            </span>
            <h3 className="font-editorial mt-1.5 text-2xl font-bold text-[#29231F]">
              Verify, Edit & Export PDF
            </h3>
            <p className="mt-2.5 text-sm leading-relaxed text-[#5F544D]">
              Review AI-flagged uncertainties, confirm family quantities, translate transcripts to
              English, and export printable heirloom recipe cards.
            </p>
          </div>
        </div>
      </section>

      {/* Featured Recipes */}
      <section className="border-y border-[#D9B99B]/45 bg-[#F4EDE2]/60 py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
                Digital Recipe Archive
              </span>
              <h2 className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
                Inside the Family Cookbook
              </h2>
            </div>
            <Link
              to="/explore"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#A65D3F] hover:text-[#8C4A30]"
            >
              Browse All Recipes
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {loading
              ? [1, 2, 3].map((k) => <RecipeCardSkeleton key={k} />)
              : featured.map((recipe) => <RecipeCard key={recipe.id} recipe={recipe} />)}
          </div>
        </div>
      </section>

      {/* Key Features & Cultural Impact */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <div className="overflow-hidden rounded-[2rem] border border-[#D9B99B] bg-white p-2 shadow-lg">
              <img
                src="/images/gajar-halwa.jpg"
                alt="Grandmother's Gajar Ka Halwa in ceramic bowl garnished with pistachios and saffron"
                className="h-80 w-full rounded-[1.5rem] object-cover"
              />
            </div>
          </div>
          <div className="lg:col-span-7">
            <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
              Built on Culinary Honesty
            </span>
            <h2 className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
              Preserving &ldquo;Andaaz Se&rdquo; Without Guesswork
            </h2>
            <p className="mt-3 text-base leading-relaxed text-[#5F544D]">
              Traditional Indian cooking relies on instinct, color shifts, and aroma rather than
              measuring spoons. When a recording doesn&apos;t mention grams or minutes, Andaaz Se
              never fabricates numbers—every item carries transparent confidence labels.
            </p>
            <div className="mt-6 grid gap-4 sm:grid-cols-2">
              {[
                'Explicitly mentioned vs. Needs confirmation badges',
                'Original regional transcripts kept intact alongside English translation',
                'Visual cooking cues linked directly to chronological steps',
                'Dedicated family tips preserving generational secrets',
              ].map((item) => (
                <div
                  key={item}
                  className="flex items-start gap-2.5 rounded-2xl border border-[#D9B99B]/55 bg-white p-3.5 text-sm text-[#29231F]"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#A65D3F]" />
                  <span>{item}</span>
                </div>
              ))}
            </div>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link
                to="/about"
                className="rounded-xl border border-[#D9B99B] bg-white px-5 py-2.5 text-sm font-semibold text-[#29231F] hover:bg-[#F3ECE1]"
              >
                Read Cultural Impact & Architecture
              </Link>
              <Link
                to="/studio"
                className="rounded-xl bg-[#A65D3F] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#8C4A30]"
              >
                Upload a Family Recording
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

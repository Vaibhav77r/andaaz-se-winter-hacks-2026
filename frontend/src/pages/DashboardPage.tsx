import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  BookOpen,
  CheckCircle2,
  Clock,
  PlusCircle,
  Sparkles,
  Upload,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { fetchDashboardStats, getApiErrorMessage } from '../api/client';
import { RecipeCard } from '../components/RecipeCard';
import { RecipeCardSkeleton } from '../components/Skeletons';
import type { DashboardStats } from '../types/recipe';

const CHART_COLORS = ['#A65D3F', '#D9B99B', '#6E4736', '#C68B59', '#81766D'];

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchDashboardStats()
      .then((data) => {
        if (active) setStats(data);
      })
      .catch((err) => {
        if (active) setError(getApiErrorMessage(err, 'Unable to load dashboard analytics.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Welcome Banner */}
      <div className="parchment-panel flex flex-wrap items-center justify-between gap-6 rounded-3xl p-6 sm:p-8">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/90 px-3 py-1 text-xs font-semibold text-[#A65D3F]">
            <Sparkles className="h-3.5 w-3.5" />
            {stats?.mode === 'live'
              ? 'LIVE AWS MODE ACTIVE'
              : 'DEMO MODE · Family Archive Workspace'}
          </span>
          <h1 className="font-editorial mt-3 text-4xl font-bold text-[#29231F]">
            Namaste, Family Kitchen Archive
          </h1>
          <p className="mt-1.5 text-sm text-[#5F544D]">
            Track preserved heirloom recipes, ongoing media processing jobs, and cookbook language coverage.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <Link
            to="/explore"
            className="inline-flex items-center gap-2 rounded-xl border border-[#D9B99B] bg-white px-4 py-2.5 text-sm font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
          >
            <BookOpen className="h-4 w-4 text-[#A65D3F]" />
            Open Cookbook
          </Link>
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 rounded-xl bg-[#A65D3F] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#8C4A30]"
          >
            <PlusCircle className="h-4 w-4" />
            Upload New Recipe
          </Link>
        </div>
      </div>

      {error && (
        <div className="mt-6 rounded-2xl border border-red-200 bg-[#FDF3F2] p-4 text-sm text-[#7D241C]">
          {error}
        </div>
      )}

      {/* Metrics Strip */}
      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="editorial-card rounded-2xl p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#81766D]">
            Total Recipes Preserved
          </p>
          <p className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
            {loading ? '—' : stats?.total_recipes ?? 0}
          </p>
          <p className="mt-1 text-xs text-[#81766D]">
            {stats?.user_preserved_recipes ?? 0} uploaded · {stats?.demo_recipes ?? 0} demo samples
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#81766D]">
            Approved Heirloom Cards
          </p>
          <p className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
            {loading ? '—' : stats?.approved_recipes ?? 0}
          </p>
          <p className="mt-1 inline-flex items-center gap-1 text-xs text-emerald-800">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Reviewed by family
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#81766D]">
            Active Processing Jobs
          </p>
          <p className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
            {loading ? '—' : stats?.active_jobs ?? 0}
          </p>
          <p className="mt-1 inline-flex items-center gap-1 text-xs text-[#81766D]">
            <Activity className="h-3.5 w-3.5 text-[#A65D3F]" />
            Asynchronous pipeline
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#81766D]">
            AWS Credentials Status
          </p>
          <p className="font-editorial mt-2 text-3xl font-bold text-[#29231F]">
            {loading ? '—' : stats?.aws_configured ? 'Detected' : 'Not Set'}
          </p>
          <p className="mt-1 text-xs text-[#81766D]">
            Running in {stats?.mode === 'live' ? 'LIVE AWS' : 'DEMO'} mode
          </p>
        </div>
      </div>

      {/* Charts */}
      {!loading && stats && (
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          <div className="editorial-card rounded-3xl p-6">
            <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
              Recipes by Spoken Language
            </h2>
            <p className="text-xs text-[#81766D]">
              Multilingual kitchen recordings preserved across Hindi, Marathi, and English
            </p>
            <div className="mt-4 h-64 w-full">
              {stats.language_breakdown.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats.language_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7D8C5" />
                    <XAxis dataKey="name" stroke="#81766D" fontSize={12} />
                    <YAxis allowDecimals={false} stroke="#81766D" fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#A65D3F" radius={[8, 8, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-sm text-[#81766D]">
                  No language metrics yet.
                </div>
              )}
            </div>
          </div>

          <div className="editorial-card rounded-3xl p-6">
            <h2 className="font-editorial text-2xl font-bold text-[#29231F]">
              Regional Cuisine Distribution
            </h2>
            <p className="text-xs text-[#81766D]">
              Culinary traditions captured across your digital recipe book
            </p>
            <div className="mt-4 h-64 w-full">
              {stats.cuisine_breakdown.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={stats.cuisine_breakdown}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="45%"
                      innerRadius={44}
                      outerRadius={74}
                      paddingAngle={3}
                    >
                      {stats.cuisine_breakdown.map((entry, idx) => (
                        <Cell
                          key={entry.name}
                          fill={CHART_COLORS[idx % CHART_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend
                      verticalAlign="bottom"
                      height={36}
                      wrapperStyle={{ fontSize: '12px', color: '#5F544D' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-sm text-[#81766D]">
                  No cuisine metrics yet.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Recently Processed Recordings */}
      <div className="mt-10">
        <div className="flex items-center justify-between">
          <h2 className="font-editorial text-3xl font-bold text-[#29231F]">
            Recently Processed Recordings
          </h2>
          <Link
            to="/upload"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#A65D3F]"
          >
            <Upload className="h-4 w-4" />
            New Upload
          </Link>
        </div>

        <div className="editorial-card mt-4 overflow-hidden rounded-3xl">
          {loading ? (
            <div className="p-6 text-sm text-[#81766D]">Loading recent processing jobs...</div>
          ) : !stats || stats.recent_jobs.length === 0 ? (
            <div className="p-8 text-center">
              <Clock className="mx-auto h-8 w-8 text-[#D9B99B]" />
              <p className="mt-2 font-medium text-[#29231F]">No uploaded recordings processed yet</p>
              <p className="mt-1 text-xs text-[#81766D]">
                Upload a video, voice note, or dish photo to watch the 7-stage AI pipeline run.
              </p>
              <Link
                to="/upload"
                className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#A65D3F] px-4 py-2 text-xs font-semibold text-white"
              >
                Upload First Recording
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#D9B99B]/50 bg-[#FAF7F0] text-xs uppercase tracking-wider text-[#81766D]">
                  <tr>
                    <th className="px-5 py-3.5">Recipe</th>
                    <th className="px-5 py-3.5">Media</th>
                    <th className="px-5 py-3.5">Language</th>
                    <th className="px-5 py-3.5">Status</th>
                    <th className="px-5 py-3.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#D9B99B]/35">
                  {stats.recent_jobs.map((job) => (
                    <tr key={job.job_id} className="hover:bg-[#FAF7F0]/60">
                      <td className="px-5 py-3.5 font-medium text-[#29231F]">
                        {job.recipe_title}
                      </td>
                      <td className="px-5 py-3.5 capitalize text-[#5F544D]">
                        {job.media_kind} · {job.original_filename}
                      </td>
                      <td className="px-5 py-3.5 text-[#5F544D]">{job.language}</td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                            job.status === 'completed'
                              ? 'bg-emerald-50 text-emerald-900'
                              : job.status === 'failed'
                                ? 'bg-red-50 text-red-800'
                                : 'bg-amber-50 text-amber-900'
                          }`}
                        >
                          {job.status} ({job.progress_percent}%)
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        {job.status === 'completed' && job.recipe_id ? (
                          <Link
                            to={`/recipes/${job.recipe_id}/review`}
                            className="font-semibold text-[#A65D3F] hover:underline"
                          >
                            Review Recipe
                          </Link>
                        ) : (
                          <Link
                            to={`/process/${job.job_id}`}
                            className="font-semibold text-[#A65D3F] hover:underline"
                          >
                            View Status
                          </Link>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Recent Recipes */}
      <div className="mt-10">
        <div className="flex items-center justify-between">
          <h2 className="font-editorial text-3xl font-bold text-[#29231F]">Recent Recipes</h2>
          <Link to="/explore" className="text-sm font-semibold text-[#A65D3F]">
            View All
          </Link>
        </div>
        <div className="mt-5 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {loading
            ? [1, 2, 3].map((k) => <RecipeCardSkeleton key={k} />)
            : stats?.recent_recipes.map((recipe) => <RecipeCard key={recipe.id} recipe={recipe} />)}
        </div>
      </div>
    </div>
  );
}

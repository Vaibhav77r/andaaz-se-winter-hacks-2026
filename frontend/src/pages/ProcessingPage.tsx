import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  RefreshCw,
  SkipForward,
  Sparkles,
} from 'lucide-react';
import {
  fetchJobTranscription,
  fetchProcessingStatus,
  getApiErrorMessage,
  startProcessingJob,
} from '../api/client';
import type { ProcessingStatus, TranscriptionInfo } from '../types/recipe';
import { useToast } from '../context/ToastContext';

export function ProcessingPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const { showToast } = useToast();
  const [statusData, setStatusData] = useState<ProcessingStatus | null>(null);
  const [transcription, setTranscription] = useState<TranscriptionInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  useEffect(() => {
    if (!jobId) return;
    let active = true;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const current = await fetchProcessingStatus(jobId);
        if (!active) return;
        setStatusData(current);
        setError(null);

        if (current.status === 'completed') {
          try {
            const tInfo = await fetchJobTranscription(jobId);
            if (active) setTranscription(tInfo);
          } catch {
            // Non-blocking
          }
          return;
        }
        if (current.status === 'failed') {
          return;
        }
        timer = window.setTimeout(poll, 1200);
      } catch (err) {
        if (!active) return;
        setError(getApiErrorMessage(err, 'Failed to fetch processing status.'));
      }
    };

    void poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [jobId]);

  const handleRetry = async () => {
    if (!jobId) return;
    setRetrying(true);
    try {
      await startProcessingJob(jobId);
      showToast('Retry Triggered', 'info', 'Re-running AI processing pipeline...');
      const refreshed = await fetchProcessingStatus(jobId);
      setStatusData(refreshed);
      window.location.reload();
    } catch (err) {
      showToast('Retry Failed', 'error', getApiErrorMessage(err));
    } finally {
      setRetrying(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
            Step 2 · Live Backend Pipeline
          </span>
          <h1 className="font-editorial mt-2 text-4xl font-bold text-[#29231F]">
            {statusData?.recipe_title || 'Processing Family Recording'}
          </h1>
          {statusData && (
            <p className="mt-1 text-sm text-[#81766D]">
              File: <span className="font-medium text-[#29231F]">{statusData.original_filename}</span> ·{' '}
              Language: <span className="font-medium text-[#29231F]">{statusData.language}</span> ·{' '}
              Mode:{' '}
              <span className="font-semibold text-[#A65D3F]">
                {statusData.mode === 'live' ? 'LIVE AWS' : 'DEMO MODE'}
              </span>
            </p>
          )}
        </div>

        <span className="rounded-full border border-[#D9B99B] bg-white px-4 py-1.5 font-mono text-xs font-semibold text-[#29231F]">
          {statusData ? `${statusData.progress_percent}%` : '...'}
        </span>
      </div>

      {error && (
        <div className="mt-6 rounded-2xl border border-red-200 bg-[#FDF3F2] p-4 text-sm text-[#7D241C]">
          {error}
        </div>
      )}

      {/* Real Progress Bar & Honest Status */}
      <div className="editorial-card mt-8 rounded-3xl p-6 sm:p-8">
        <div className="flex items-center justify-between text-sm">
          <span className="font-semibold text-[#29231F]">
            {statusData?.status === 'completed'
              ? 'Processing Complete'
              : statusData?.status === 'failed'
                ? 'Processing Failed'
                : 'Processing in Progress'}
          </span>
          <span className="text-xs text-[#81766D]">
            Real backend job status · No estimated completion times invented
          </span>
        </div>

        <div className="mt-3 h-3 w-full overflow-hidden rounded-full bg-[#EFE6D8]">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              statusData?.status === 'failed' ? 'bg-[#8E3524]' : 'bg-[#A65D3F]'
            }`}
            style={{ width: `${statusData?.progress_percent ?? 10}%` }}
          />
        </div>

        <p className="mt-3 text-sm text-[#5F544D]">
          {statusData?.status_message || 'Contacting processing worker...'}
        </p>

        {/* 7 Stage Stepper */}
        <div className="mt-7 space-y-3">
          {(statusData?.stages ?? []).map((stage, idx) => {
            const isActive = stage.status === 'in_progress';
            const isDone = stage.status === 'completed';
            const isSkipped = stage.status === 'skipped';
            const isFailed = stage.status === 'failed';

            return (
              <div
                key={stage.key}
                className={`flex items-start gap-4 rounded-2xl border p-4 transition ${
                  isActive
                    ? 'border-[#A65D3F] bg-[#FAF7F0]'
                    : isFailed
                      ? 'border-red-300 bg-[#FDF3F2]'
                      : isDone
                        ? 'border-emerald-200/80 bg-[#F7FBF8]'
                        : 'border-[#D9B99B]/45 bg-white'
                }`}
              >
                <div className="mt-0.5">
                  {isDone ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-700" />
                  ) : isActive ? (
                    <Loader2 className="h-5 w-5 animate-spin text-[#A65D3F]" />
                  ) : isFailed ? (
                    <AlertCircle className="h-5 w-5 text-[#8E3524]" />
                  ) : isSkipped ? (
                    <SkipForward className="h-5 w-5 text-[#81766D]" />
                  ) : (
                    <span className="flex h-5 w-5 items-center justify-center rounded-full border border-[#D9B99B] font-mono text-[11px] text-[#81766D]">
                      {idx + 1}
                    </span>
                  )}
                </div>

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-[#29231F]">
                      {idx + 1}. {stage.label}
                    </p>
                    <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-[11px] font-medium capitalize text-[#81766D] ring-1 ring-[#D9B99B]/50">
                      {stage.status.replace('_', ' ')}
                    </span>
                  </div>
                  {stage.message && (
                    <p className="mt-1 text-xs text-[#5F544D]">{stage.message}</p>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Failure Retry */}
        {statusData?.status === 'failed' && (
          <div className="mt-6 rounded-2xl border border-red-200 bg-[#FDF3F2] p-5">
            <p className="text-sm font-semibold text-[#7D241C]">
              Pipeline Stopped: {statusData.error_message}
            </p>
            <p className="mt-1 text-xs text-[#7D241C]/80">
              In LIVE AWS mode, Andaaz Se never falls back silently to simulated output. Verify your
              AWS configuration or retry the job.
            </p>
            <button
              type="button"
              onClick={handleRetry}
              disabled={retrying}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#A65D3F] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#8C4A30]"
            >
              <RefreshCw className="h-4 w-4" />
              {retrying ? 'Retrying...' : 'Retry Processing'}
            </button>
          </div>
        )}

        {/* Completion CTA + Transcript Preview */}
        {statusData?.status === 'completed' && statusData.recipe_id && (
          <div className="mt-7 space-y-5">
            {transcription && (
              <div className="parchment-panel rounded-2xl p-5">
                <p className="text-xs font-bold uppercase tracking-wider text-[#A65D3F]">
                  Captured Original Transcript ({transcription.language})
                </p>
                <p className="mt-2 text-sm leading-relaxed text-[#29231F]">
                  {transcription.transcript ||
                    'No spoken audio track was detected; recipe generated from visual observations.'}
                </p>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-end gap-3">
              <Link
                to={`/recipes/${statusData.recipe_id}`}
                className="rounded-xl border border-[#D9B99B] bg-white px-5 py-3 text-sm font-semibold text-[#29231F] hover:bg-[#FAF7F0]"
              >
                Read Cookbook View
              </Link>
              <Link
                to={`/recipes/${statusData.recipe_id}/review`}
                className="inline-flex items-center gap-2 rounded-2xl bg-[#A65D3F] px-6 py-3 text-sm font-semibold text-white shadow-md hover:bg-[#8C4A30]"
              >
                <Sparkles className="h-4 w-4" />
                Review &amp; Approve Generated Recipe
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

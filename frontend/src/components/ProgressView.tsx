import { Skeleton } from "./ui";
import type { JobStatus } from "../types";

const TIPS = [
  "reading every film you've logged — from your profile or your export.",
  "your ratings and likes build the taste profile.",
  "posters, genres and directors come from tmdb.",
  "the diary powers the watch calendar and streaks.",
  "recommendations exclude everything you've seen.",
];

export function ProgressView({ job }: { job: JobStatus | null }) {
  const progress = Math.round((job?.progress ?? 0) * 100);
  const label = job?.stage_label ?? "starting up";
  const tip = TIPS[Math.floor((progress / 100) * TIPS.length) % TIPS.length];

  return (
    <div className="mx-auto max-w-4xl px-6 py-20">
      <div className="mx-auto max-w-md animate-fade-in">
        <p className="label">analyzing</p>
        <h2 className="mt-3 flex items-center gap-2 text-lg text-fg">
          <span className="text-accent">&gt;</span>
          <span>{label}…</span>
          <span className="animate-blink text-accent">▋</span>
        </h2>
        <div className="mt-6 h-px w-full overflow-hidden bg-ink-line">
          <div
            className="h-px bg-accent transition-all duration-700 ease-out"
            style={{ width: `${Math.max(3, progress)}%` }}
          />
        </div>
        <div className="mt-2 flex justify-between text-xs text-fg-faint">
          <span>{progress}%</span>
          <span>{tip}</span>
        </div>
      </div>

      {/* skeleton preview of the dashboard to come */}
      <div className="mt-16 grid grid-cols-1 gap-10 lg:grid-cols-[minmax(0,1fr)_300px]" aria-hidden>
        <div className="space-y-8">
          <div className="flex items-center gap-5">
            <Skeleton className="h-16 w-16" />
            <div className="space-y-3">
              <Skeleton className="h-6 w-48" />
              <Skeleton className="h-3 w-64" />
            </div>
          </div>
          <div className="grid grid-cols-4 gap-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="aspect-[2/3]" />
            ))}
          </div>
          <div className="grid grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-20" />
            ))}
          </div>
          <div className="grid grid-cols-6 gap-x-3 gap-y-5">
            {Array.from({ length: 12 }).map((_, i) => (
              <Skeleton key={i} className="aspect-[2/3]" />
            ))}
          </div>
        </div>
        <div className="space-y-6">
          <Skeleton className="h-32" />
          <Skeleton className="h-48" />
        </div>
      </div>
    </div>
  );
}

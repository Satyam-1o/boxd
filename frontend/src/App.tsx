import { useCallback, useEffect, useState } from "react";
import { BlindSpots } from "./components/BlindSpots";
import { Dashboard } from "./components/Dashboard";
import { ExportUpload } from "./components/ExportUpload";
import { Landing } from "./components/Landing";
import { ProgressView } from "./components/ProgressView";
import { Recommendations } from "./components/Recommendations";
import { SharedWrapped } from "./components/Wrapped";
import { useAnalyze } from "./hooks/useAnalyze";
import { readWrappedFromLocation, type WrappedView } from "./share";
import { Logo } from "./components/Logo";

function clearHash() {
  const url = new URL(window.location.href);
  url.hash = "";
  url.searchParams.delete("w");
  window.history.replaceState(null, "", url.pathname + url.search);
}

export default function App() {
  const { job, loading, error, analyze, analyzeExport, reset } = useAnalyze();
  const [shared, setShared] = useState<WrappedView | null>(() => readWrappedFromLocation());

  useEffect(() => {
    const onHash = () => setShared(readWrappedFromLocation());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const handleAnalyze = useCallback(
    (profile: string) => {
      clearHash();
      setShared(null);
      analyze(profile);
    },
    [analyze],
  );

  const handleExport = useCallback(
    (file: File) => {
      clearHash();
      setShared(null);
      analyzeExport(file);
    },
    [analyzeExport],
  );

  const handleReset = useCallback(() => {
    clearHash();
    setShared(null);
    reset();
  }, [reset]);

  const done = job?.status === "done" && job.result ? job.result : null;
  const jobError = job?.status === "error" ? job.error ?? "Analysis failed." : null;
  const failure = error ?? jobError;
  const showProgress = loading || job?.status === "running" || job?.status === "queued";
  const view = done
    ? "done"
    : shared
      ? "shared"
      : failure
        ? "error"
        : showProgress
          ? "progress"
          : "landing";

  return (
    <div className="flex min-h-full flex-col">
      <header className="sticky top-0 z-30 border-b border-ink-line bg-ink-bg/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <button
            onClick={handleReset}
            className="flex items-center gap-2.5 text-fg transition-opacity hover:opacity-80"
          >
            <Logo size={22} className="text-fg" />
            <span className="text-lg font-semibold tracking-tight lowercase">boxd</span>
          </button>
          <nav className="flex items-center gap-7">
            {done && (
              <button onClick={handleReset} className="link text-[13px]">
                analyze another ↗
              </button>
            )}
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <div key={view} className="animate-fade-in">
          {done ? (
            <>
              <Dashboard result={done} jobId={job?.job_id} />
              <div className="mx-auto max-w-6xl px-6">
                <Recommendations
                  key={job?.job_id}
                  jobId={job?.job_id}
                  items={done.recommendations}
                  available={done.recommendations_available}
                  note={done.recommendations_note}
                />
                <BlindSpots items={done.blind_spots} />
              </div>
            </>
          ) : shared ? (
            <SharedWrapped view={shared} onOwn={handleReset} />
          ) : failure ? (
            <div className="mx-auto max-w-xl px-6 py-24 text-center">
              <h2 className="text-xl text-fg">couldn't analyze that profile</h2>
              <p className="mt-4 rounded-xl border border-accent-rust/40 bg-accent-rust/10 px-4 py-3 text-left text-sm text-accent-rust">
                {failure}
              </p>
              <div className="mt-5 text-left">
                <ExportUpload onExport={handleExport} loading={loading} />
              </div>
              <button
                onClick={handleReset}
                className="mt-6 rounded-lg bg-fg px-5 py-2 text-xs text-ink-bg transition-colors hover:bg-accent hover:text-white"
              >
                try another profile
              </button>
            </div>
          ) : showProgress ? (
            <ProgressView job={job} />
          ) : (
            <Landing
              onAnalyze={handleAnalyze}
              onExport={handleExport}
              loading={loading}
              error={error}
            />
          )}
        </div>
      </main>

      <footer className="border-t border-ink-line py-8">
        <div className="mx-auto max-w-6xl px-6 text-xs text-fg-faint">
          a personal project · not affiliated with letterboxd or tmdb
        </div>
      </footer>
    </div>
  );
}
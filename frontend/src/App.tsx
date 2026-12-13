import { Dashboard } from "./components/Dashboard";
import { Landing } from "./components/Landing";
import { ProgressView } from "./components/ProgressView";
import { Recommendations } from "./components/Recommendations";
import { useAnalyze } from "./hooks/useAnalyze";

const NAV = ["films", "lists", "members", "journal"];

export default function App() {
  const { job, loading, error, analyze, reset } = useAnalyze();

  const done = job?.status === "done" && job.result ? job.result : null;
  const jobError = job?.status === "error" ? job.error ?? "Analysis failed." : null;
  const failure = error ?? jobError;
  const showProgress = loading || job?.status === "running" || job?.status === "queued";
  const view = done ? "done" : failure ? "error" : showProgress ? "progress" : "landing";

  return (
    <div className="flex min-h-full flex-col">
      <header className="sticky top-0 z-30 border-b border-ink-line bg-ink-bg/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <button
            onClick={reset}
            className="flex items-center gap-2 text-fg transition-opacity hover:opacity-80"
          >
            <span className="text-lg font-semibold tracking-tight lowercase">boxd</span>
            <span className="mt-1 h-1.5 w-1.5 rounded-full bg-accent" />
          </button>
          <nav className="hidden items-center gap-7 sm:flex">
            {NAV.map((item) => (
              <span
                key={item}
                className="text-[13px] lowercase text-fg-muted transition-colors hover:text-fg"
              >
                {item}
              </span>
            ))}
            {done && (
              <button onClick={reset} className="link text-[13px]">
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
              <Dashboard result={done} />
              <div className="mx-auto max-w-6xl px-6">
                <Recommendations
                  items={done.recommendations}
                  available={done.recommendations_available}
                  note={done.recommendations_note}
                />
              </div>
            </>
          ) : failure ? (
            <div className="mx-auto max-w-xl px-6 py-28 text-center">
              <h2 className="text-xl text-fg">couldn't analyze that profile</h2>
              <p className="mt-4 rounded-xl border border-accent-rust/40 bg-accent-rust/10 px-4 py-3 text-sm text-accent-rust">
                {failure}
              </p>
              <button
                onClick={reset}
                className="mt-8 rounded-lg bg-fg px-5 py-2 text-xs text-ink-bg transition-colors hover:bg-accent hover:text-white"
              >
                try again
              </button>
            </div>
          ) : showProgress ? (
            <ProgressView job={job} />
          ) : (
            <Landing onAnalyze={analyze} loading={loading} error={error} />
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

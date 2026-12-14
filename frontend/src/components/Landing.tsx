import { useState, type FormEvent } from "react";
import { ExportUpload } from "./ExportUpload";
import { Pill, Reveal } from "./ui";

const FEATURES = [
  {
    n: "01",
    title: "full stats breakdown",
    body: "every film you've logged, mapped into genres, directors, decades, languages and themes.",
  },
  {
    n: "02",
    title: "favourites & records",
    body: "your top four, five-star shelf, comfort rewatches, streaks and all-time records.",
  },
  {
    n: "03",
    title: "watch calendar",
    body: "a github-style heatmap of your diary — click any day to see what you watched.",
  },
  {
    n: "04",
    title: "recommendations",
    body: "taste-ranked picks of films you haven't seen, each with a reason why, refreshed on demand.",
  },
  {
    n: "05",
    title: "blind spots",
    body: "acclaimed classics in the genres you love that somehow slipped past you.",
  },
  {
    n: "06",
    title: "wrapped card",
    body: "a shareable summary card — download the image or copy a link with a live preview.",
  },
];

const STEPS = [
  [
    "input",
    "paste a public profile — or upload your letterboxd data export, which always works.",
  ],
  ["analyze", "we read your whole library and enrich it with tmdb metadata."],
  ["explore", "browse your stats, share your wrapped, and find your next film."],
];

export function Landing({
  onAnalyze,
  onExport,
  loading,
  error,
}: {
  onAnalyze: (profile: string) => void;
  onExport: (file: File) => void;
  loading: boolean;
  error: string | null;
}) {
  const [value, setValue] = useState("");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (value.trim()) onAnalyze(value.trim());
  };

  const form = (
    <form onSubmit={submit} className="w-full">
      <div className="flex items-center gap-3 rounded-xl border border-ink-line bg-ink-panel px-4 py-3 transition-colors duration-300 focus-within:border-accent/70">
        <span className="select-none text-accent">$</span>
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="letterboxd.com/username"
          spellCheck={false}
          className="flex-1 bg-transparent text-fg outline-none placeholder:text-fg-faint"
        />
        {!value && (
          <span className="animate-blink select-none text-accent" aria-hidden>
            ▋
          </span>
        )}
        <button
          type="submit"
          disabled={loading || !value.trim()}
          className="shrink-0 rounded-lg bg-fg px-4 py-1.5 text-xs font-medium text-ink-bg transition-all duration-300 hover:bg-accent hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
        >
          {loading ? "running…" : "run ↗"}
        </button>
      </div>
    </form>
  );

  return (
    <div className="relative overflow-hidden">
      {/* ambient glow */}
      <div className="pointer-events-none absolute -top-24 left-1/2 -z-10 h-72 w-72 -translate-x-1/2 rounded-full bg-accent/20 blur-[100px] animate-glow" />
      <div
        className="pointer-events-none absolute right-0 top-40 -z-10 h-56 w-56 rounded-full bg-accent-rust/15 blur-[100px] animate-glow"
        style={{ animationDelay: "1.5s" }}
      />

      <div className="mx-auto max-w-3xl px-6 pt-24 sm:pt-32">
        <Reveal>
          <Pill dot tone="green">
            letterboxd → stats + recommendations
          </Pill>
        </Reveal>
        <Reveal delay={80}>
          <h1 className="mt-6 text-4xl leading-[1.1] tracking-tight text-fg sm:text-6xl">
            analyze your <span className="font-serif italic text-accent">letterboxd</span>.
          </h1>
        </Reveal>
        <Reveal delay={160}>
          <p className="mt-5 max-w-xl text-fg-muted">
            paste a public profile and get your whole film library broken down —
            plus picks for films you haven't seen yet.
          </p>
        </Reveal>
        <Reveal delay={240}>
          <div className="mt-9 max-w-xl">{form}</div>
        </Reveal>
        <Reveal delay={280}>
          <div className="mt-3 max-w-xl">
            <ExportUpload onExport={onExport} loading={loading} />
          </div>
        </Reveal>
        {error && (
          <Reveal>
            <p className="mt-4 max-w-xl rounded-lg border border-accent-rust/40 bg-accent-rust/10 px-4 py-3 text-sm text-accent-rust">
              {error}
            </p>
          </Reveal>
        )}
        <Reveal delay={320}>
          <p className="mt-4 text-xs text-fg-faint">
            try{" "}
            <button
              type="button"
              className="link"
              onClick={() => setValue("letterboxd.com/dave")}
            >
              letterboxd.com/dave
            </button>
          </p>
        </Reveal>
      </div>

      {/* what you get */}
      <div className="mx-auto mt-24 max-w-5xl px-6">
        <Reveal>
          <div className="rule mb-6" />
          <p className="label">what you get</p>
        </Reveal>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f, i) => (
            <Reveal key={f.n} delay={i * 60}>
              <div className="panel h-full p-5 transition-colors duration-300 hover:border-ink-line2">
                <span className="tabular-nums text-fg-faint">{f.n}</span>
                <div className="mt-2 text-fg">{f.title}</div>
                <p className="mt-1 text-sm text-fg-muted">{f.body}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </div>

      {/* preview */}
      <div className="mx-auto mt-24 max-w-5xl px-6">
        <Reveal>
          <div className="rule mb-6" />
          <p className="label">a look inside</p>
        </Reveal>
        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <Reveal delay={60}>
            <div className="panel p-6">
              <div className="flex items-baseline justify-between">
                <span className="text-sm text-fg-muted">@yourname</span>
                <span className="label">stats</span>
              </div>
              <div className="mt-5 text-4xl font-semibold tabular-nums">2,627</div>
              <div className="text-sm text-fg-faint">films watched</div>
              <div className="mt-5 grid grid-cols-3 gap-3">
                {[
                  ["avg", "3.65"],
                  ["hours", "721"],
                  ["streak", "14d"],
                ].map(([l, v]) => (
                  <div key={l}>
                    <div className="text-lg tabular-nums text-white">{v}</div>
                    <div className="text-[10px] uppercase tracking-wider text-fg-faint">{l}</div>
                  </div>
                ))}
              </div>
              <div className="mt-6 space-y-2">
                {[
                  ["drama", 92],
                  ["comedy", 64],
                  ["thriller", 51],
                ].map(([l, p]) => (
                  <div key={l}>
                    <div className="flex justify-between text-[11px] text-fg-muted">
                      <span>{l}</span>
                    </div>
                    <div className="mt-1 h-1.5 rounded-full bg-ink-panel2">
                      <div className="h-full rounded-full bg-accent/80" style={{ width: `${p}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Reveal>
          <Reveal delay={120}>
            <div className="panel p-6">
              <div className="flex items-baseline justify-between">
                <span className="text-sm text-fg-muted">wrapped</span>
                <span className="label">share card</span>
              </div>
              <div className="mt-5 text-2xl font-semibold">Your year in film</div>
              <div className="mt-4 grid grid-cols-4 gap-2">
                {["from-amber-500/40", "from-sky-500/40", "from-emerald-500/40", "from-rose-500/40"].map(
                  (g, i) => (
                    <div
                      key={i}
                      className={`aspect-[2/3] rounded border border-ink-line bg-gradient-to-br ${g} to-transparent`}
                    />
                  ),
                )}
              </div>
              <div className="mt-5 space-y-2 text-sm">
                {[
                  ["top genre", "drama"],
                  ["top director", "denis villeneuve"],
                  ["top actor", "brad pitt"],
                ].map(([l, v]) => (
                  <div key={l} className="flex justify-between">
                    <span className="text-fg-muted">{l}</span>
                    <span className="text-white">{v}</span>
                  </div>
                ))}
              </div>
              <div className="mt-5 flex gap-2 text-[11px] text-fg-faint">
                <span className="rounded bg-ink-panel2 px-2 py-1 text-fg">download png</span>
                <span className="rounded bg-accent/15 px-2 py-1 text-accent">share link ↗</span>
              </div>
            </div>
          </Reveal>
        </div>
      </div>

      {/* how it works */}
      <div className="mx-auto mt-24 max-w-5xl px-6">
        <Reveal>
          <div className="rule mb-6" />
          <p className="label">how it works</p>
        </Reveal>
        <ol className="mt-6 grid gap-6 sm:grid-cols-3">
          {STEPS.map(([title, body], i) => (
            <Reveal key={title} delay={i * 80}>
              <li>
                <div className="text-2xl font-semibold text-fg-faint">
                  {String(i + 1).padStart(2, "0")}
                </div>
                <div className="mt-2 text-fg">{title}</div>
                <p className="mt-1 text-sm text-fg-muted">{body}</p>
              </li>
            </Reveal>
          ))}
        </ol>
      </div>

      {/* cta */}
      <div className="mx-auto mt-24 max-w-3xl px-6 pb-24">
        <Reveal>
          <div className="rule mb-8" />
          <h2 className="text-2xl tracking-tight text-fg sm:text-3xl">
            ready to see your taste?
          </h2>
          <div className="mt-5 max-w-xl">{form}</div>
          <p className="mt-4 text-xs text-fg-faint">free · no account · public profiles only</p>
        </Reveal>
      </div>
    </div>
  );
}
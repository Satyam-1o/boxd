import { useState, type FormEvent } from "react";
import { Pill, Reveal } from "./ui";

const FEATURES = [
  {
    n: "01",
    title: "full taste breakdown",
    body: "every film you've logged, mapped into genres, directors, decades and themes.",
  },
  {
    n: "02",
    title: "favourites & activity",
    body: "your top four, a github-style watch calendar, and the numbers behind it all.",
  },
  {
    n: "03",
    title: "films you'll love",
    body: "recommendations that skip what you've seen, each with a reason why.",
  },
];

export function Landing({
  onAnalyze,
  loading,
  error,
}: {
  onAnalyze: (profile: string) => void;
  loading: boolean;
  error: string | null;
}) {
  const [value, setValue] = useState("");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (value.trim()) onAnalyze(value.trim());
  };

  return (
    <div className="relative mx-auto max-w-3xl overflow-hidden px-6 py-24 sm:py-32">
      {/* ambient glow */}
      <div className="pointer-events-none absolute -top-24 left-1/2 -z-10 h-72 w-72 -translate-x-1/2 rounded-full bg-accent/20 blur-[100px] animate-glow" />
      <div className="pointer-events-none absolute right-0 top-40 -z-10 h-56 w-56 rounded-full bg-accent-rust/15 blur-[100px] animate-glow" style={{ animationDelay: "1.5s" }} />

      <Reveal>
        <Pill dot tone="green">
          letterboxd → stats + recommendations
        </Pill>
      </Reveal>

      <Reveal delay={80}>
        <h1 className="mt-6 text-4xl leading-[1.1] tracking-tight text-fg sm:text-6xl">
          analyze your{" "}
          <span className="font-serif italic text-accent">letterboxd</span>.
        </h1>
      </Reveal>

      <Reveal delay={160}>
        <p className="mt-5 max-w-xl text-fg-muted">
          paste a public profile and get your whole film library broken down —
          plus picks for films you haven't seen yet.
        </p>
      </Reveal>

      <Reveal delay={240}>
        <form onSubmit={submit} className="mt-10">
          <div className="flex items-center gap-3 rounded-xl border border-ink-line bg-ink-panel px-4 py-3 transition-colors duration-300 focus-within:border-accent/70">
            <span className="select-none text-accent">$</span>
            <input
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder="letterboxd.com/username"
              spellCheck={false}
              autoFocus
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
      </Reveal>

      {error && (
        <Reveal>
          <p className="mt-4 rounded-lg border border-accent-rust/40 bg-accent-rust/10 px-4 py-3 text-sm text-accent-rust">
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

      <div className="mt-20">
        <Reveal delay={360}>
          <div className="rule mb-6" />
        </Reveal>
        <ol className="space-y-6">
          {FEATURES.map((f, i) => (
            <Reveal key={f.n} delay={400 + i * 80}>
              <li className="flex gap-4">
                <span className="tabular-nums text-fg-faint">{f.n}</span>
                <div>
                  <div className="text-fg">{f.title}</div>
                  <div className="text-sm text-fg-muted">{f.body}</div>
                </div>
              </li>
            </Reveal>
          ))}
        </ol>
      </div>
    </div>
  );
}

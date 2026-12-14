import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { searchJobFilms } from "../api";
import type { FilmCard } from "../types";
import { Poster } from "./ui";

/**
 * Letterboxd exports don't include the four films you pinned on your profile,
 * so let people choose them from their own library. The choice is kept locally
 * and flows into the Wrapped card + share link.
 */
export function FavoritePicker({
  jobId,
  initial,
  onSave,
  onReset,
  onClose,
}: {
  jobId: string;
  initial: FilmCard[];
  onSave: (films: FilmCard[]) => void;
  onReset: () => void;
  onClose: () => void;
}) {
  const [selected, setSelected] = useState<FilmCard[]>(initial.slice(0, 4));
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<FilmCard[]>([]);
  const [loading, setLoading] = useState(true);
  const request = useRef(0);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  useEffect(() => {
    const id = ++request.current;
    setLoading(true);
    const timer = window.setTimeout(async () => {
      try {
        const films = await searchJobFilms(jobId, query.trim());
        if (request.current === id) setResults(films);
      } catch {
        if (request.current === id) setResults([]);
      } finally {
        if (request.current === id) setLoading(false);
      }
    }, query ? 220 : 0);
    return () => window.clearTimeout(timer);
  }, [jobId, query]);

  const has = (film: FilmCard) => selected.some((f) => f.slug === film.slug);
  const full = selected.length >= 4;

  const toggle = (film: FilmCard) => {
    if (has(film)) {
      setSelected((current) => current.filter((f) => f.slug !== film.slug));
    } else if (!full) {
      setSelected((current) => [...current, film]);
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center overflow-y-auto overscroll-contain bg-black/80 p-4 backdrop-blur-sm sm:items-center"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="pick your favourite films"
    >
      <div
        className="my-auto w-full max-w-3xl animate-fade-up rounded-2xl border border-ink-line bg-ink-bg p-5 sm:p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-baseline justify-between gap-3">
          <div>
            <p className="label">favourite films</p>
            <h3 className="mt-1 text-lg text-fg">pick your top four</h3>
          </div>
          <button
            onClick={onClose}
            className="text-xs text-fg-faint transition-colors hover:text-fg"
          >
            close ✕
          </button>
        </div>

        <div className="mt-4 grid grid-cols-4 gap-3">
          {Array.from({ length: 4 }).map((_, i) => {
            const film = selected[i];
            return (
              <div key={i}>
                <div
                  className={`relative aspect-[2/3] overflow-hidden rounded-lg border ${
                    film ? "border-accent/60" : "border-dashed border-ink-line"
                  } bg-ink-panel2`}
                >
                  {film ? (
                    <>
                      <Poster src={film.poster_url} alt={film.title} />
                      <button
                        onClick={() => toggle(film)}
                        title="remove"
                        className="absolute right-1 top-1 grid h-5 w-5 place-items-center rounded bg-black/70 text-[10px] text-white transition-colors hover:bg-accent"
                      >
                        ✕
                      </button>
                    </>
                  ) : (
                    <div className="grid h-full w-full place-items-center text-lg text-fg-faint">
                      {i + 1}
                    </div>
                  )}
                </div>
                <div className="mt-1 truncate text-[11px] text-fg-muted">
                  {film?.title ?? "empty"}
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-6 flex items-center gap-3 rounded-xl border border-ink-line bg-ink-panel px-4 py-2.5 transition-colors focus-within:border-accent/70">
          <span className="select-none text-accent">/</span>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="search the films you've watched"
            spellCheck={false}
            autoFocus
            className="flex-1 bg-transparent text-sm text-fg outline-none placeholder:text-fg-faint"
          />
          {loading && <span className="text-[11px] text-fg-faint">searching…</span>}
        </div>

        <div className="mt-4 max-h-[46vh] overflow-y-auto pr-1">
          {results.length === 0 && !loading ? (
            <p className="py-10 text-center text-sm text-fg-faint">
              no films match “{query}”.
            </p>
          ) : (
            <div className="grid grid-cols-4 gap-3 sm:grid-cols-6">
              {results.map((film) => {
                const chosen = has(film);
                const dimmed = !chosen && full;
                return (
                  <button
                    key={film.slug}
                    onClick={() => toggle(film)}
                    disabled={dimmed}
                    title={film.title}
                    className={`group text-left transition-opacity ${
                      dimmed ? "cursor-not-allowed opacity-35" : ""
                    }`}
                  >
                    <div
                      className={`relative aspect-[2/3] overflow-hidden rounded-lg border transition-all duration-200 ${
                        chosen
                          ? "border-accent ring-1 ring-accent"
                          : "border-ink-line group-hover:border-accent/50"
                      }`}
                    >
                      <Poster src={film.poster_url} alt={film.title} />
                      {chosen && (
                        <span className="absolute right-1 top-1 grid h-5 w-5 place-items-center rounded bg-accent text-[10px] font-semibold text-white">
                          {selected.findIndex((f) => f.slug === film.slug) + 1}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 truncate text-[11px] text-fg-muted">
                      {film.title}
                    </div>
                    <div className="text-[10px] text-fg-faint">{film.year ?? ""}</div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-ink-line pt-4">
          <p className="text-[11px] text-fg-faint">
            {full
              ? "four selected — remove one to swap."
              : `${selected.length} of 4 selected.`}
          </p>
          <div className="flex items-center gap-2">
            <button
              onClick={onReset}
              className="rounded-lg border border-ink-line px-3 py-1.5 text-xs text-fg-muted transition-colors hover:border-accent/50 hover:text-fg"
            >
              reset
            </button>
            <button
              onClick={() => onSave(selected)}
              disabled={selected.length === 0}
              className="rounded-lg bg-fg px-4 py-1.5 text-xs font-medium text-ink-bg transition-colors hover:bg-accent hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
            >
              save
            </button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}

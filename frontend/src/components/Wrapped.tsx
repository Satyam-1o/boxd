import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { toPng } from "html-to-image";
import type { AnalyzeResult, FilmCard } from "../types";
import { buildWrappedView, wrappedLink, type WrappedView } from "../share";

function fmt(v: number | null | undefined): string {
  return v == null ? "—" : v.toLocaleString();
}

function WrappedCard({
  view,
  innerRef,
}: {
  view: WrappedView;
  innerRef: React.RefObject<HTMLDivElement>;
}) {
  const poster = (src?: string | null, title?: string) =>
    src ? (
      <img src={src} alt={title ?? ""} className="h-full w-full object-cover" />
    ) : (
      <div className="flex h-full w-full items-center justify-center bg-[#141414] p-1 text-center text-[9px] leading-tight text-[#5f5f5f]">
        {title}
      </div>
    );

  return (
    <div
      ref={innerRef}
      className="w-[560px] max-w-full rounded-2xl border border-[#1e1e1e] bg-[#0a0a0a] p-8 text-[#e6e6e6]"
      style={{ fontFamily: "'JetBrains Mono', ui-monospace, monospace" }}
    >
      <div className="flex items-baseline justify-between">
        <span className="text-lg font-semibold lowercase tracking-tight">boxd.</span>
        <span className="text-[10px] uppercase tracking-[0.22em] text-[#5f5f5f]">wrapped</span>
      </div>

      <div className="mt-8">
        <div className="text-3xl font-semibold tracking-tight">
          {view.displayName ?? view.username}
        </div>
        <div className="mt-1 text-sm text-[#8a8a8a]">
          @{view.username}
          {view.memberSince ? ` · since ${view.memberSince}` : ""}
        </div>
      </div>

      <div className="mt-7">
        <div className="text-6xl font-bold tabular-nums leading-none">{fmt(view.films)}</div>
        <div className="mt-2 text-sm text-[#8a8a8a]">films watched</div>
      </div>

      {view.posters.length > 0 && (
        <div className="mt-7 grid grid-cols-4 gap-2">
          {view.posters.slice(0, 4).map((f, i) => (
            <div
              key={`${f.title}-${i}`}
              className="aspect-[2/3] overflow-hidden rounded border border-[#1e1e1e] bg-[#141414]"
            >
              {poster(f.url, f.title)}
            </div>
          ))}
        </div>
      )}

      <div className="mt-7 grid grid-cols-4 gap-3 border-y border-[#1e1e1e] py-4">
        {[
          ["avg", view.avgRating != null ? `${view.avgRating}★` : "—"],
          ["hours", view.hours != null ? fmt(Math.round(view.hours)) : "—"],
          ["liked", fmt(view.liked)],
          ["streak", view.streak ? `${view.streak}d` : "—"],
        ].map(([label, value]) => (
          <div key={label}>
            <div className="text-lg font-semibold tabular-nums text-white">{value}</div>
            <div className="text-[9px] uppercase tracking-[0.14em] text-[#5f5f5f]">{label}</div>
          </div>
        ))}
      </div>

      <div className="mt-5 space-y-2 text-sm">
        {[
          ["top genre", view.topGenre ?? "—"],
          ["top director", view.topDirector ?? "—"],
          ["top actor", view.topActor ?? "—"],
        ].map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-4">
            <span className="text-[#8a8a8a]">{label}</span>
            <span className="truncate text-right text-white">{value}</span>
          </div>
        ))}
      </div>

      <div className="mt-7 flex items-baseline justify-between border-t border-[#1e1e1e] pt-4 text-[11px] text-[#5f5f5f]">
        <span>made with boxd</span>
        <span className="tabular-nums">
          {view.thisYear} films in {view.year}
        </span>
      </div>
    </div>
  );
}

export function ShareWrapped({
  result,
  favorites,
}: {
  result: AnalyzeResult;
  favorites?: FilmCard[];
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="rounded bg-accent/15 px-3 py-1.5 text-[11px] font-medium text-accent transition-colors hover:bg-accent/25"
      >
        share wrapped ↗
      </button>
      {open && (
        <WrappedModal
          result={result}
          favorites={favorites}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}

function WrappedModal({
  result,
  favorites,
  onClose,
}: {
  result: AnalyzeResult;
  favorites?: FilmCard[];
  onClose: () => void;
}) {
  const view = buildWrappedView(result, favorites);
  const cardRef = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  const caption =
    `I've watched ${view.films.toLocaleString()} films` +
    (view.avgRating != null ? ` — avg ${view.avgRating}★` : "") +
    (view.topGenre ? `, mostly ${view.topGenre}` : "") +
    `.\n\nmy boxd wrapped 👇`;

  const render = async (): Promise<string | null> => {
    if (!cardRef.current) return null;
    try {
      return await toPng(cardRef.current, {
        pixelRatio: 2,
        cacheBust: true,
        skipFonts: true,
        backgroundColor: "#0a0a0a",
      });
    } catch {
      setMsg("couldn't render the image — try once more");
      return null;
    }
  };

  const download = async () => {
    setBusy(true);
    setMsg(null);
    const dataUrl = await render();
    if (dataUrl) {
      const a = document.createElement("a");
      a.href = dataUrl;
      a.download = `boxd-wrapped-${view.username}.png`;
      a.click();
      setMsg("image downloaded");
    }
    setBusy(false);
  };

  const shareLink = async () => {
    setMsg(null);
    const link = wrappedLink(view);
    try {
      await navigator.clipboard.writeText(link);
      setMsg("shareable link copied");
    } catch {
      setMsg("couldn't copy link — long-press to copy the URL");
    }
  };

  const copyCaption = async () => {
    setMsg(null);
    try {
      await navigator.clipboard.writeText(caption);
      setMsg("caption copied");
    } catch {
      setMsg("copy failed");
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center overflow-y-auto overscroll-contain bg-black/80 p-4 backdrop-blur-sm sm:items-center"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="my-auto w-full max-w-[560px] animate-fade-up"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <span className="text-[11px] uppercase tracking-[0.16em] text-fg-faint">
            share your wrapped
          </span>
          <button
            onClick={onClose}
            className="text-xs text-fg-faint transition-colors hover:text-fg"
          >
            close ✕
          </button>
        </div>

        <WrappedCard view={view} innerRef={cardRef} />

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            onClick={download}
            disabled={busy}
            className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-ink-bg transition-colors hover:bg-accent hover:text-white disabled:opacity-50"
          >
            {busy ? "working…" : "download png"}
          </button>
          <button
            onClick={shareLink}
            className="rounded-lg bg-accent/15 px-4 py-2 text-xs font-medium text-accent transition-colors hover:bg-accent/25"
          >
            share link ↗
          </button>
          <button
            onClick={copyCaption}
            className="rounded-lg border border-ink-line px-4 py-2 text-xs text-fg-muted transition-colors hover:border-accent/60 hover:text-fg"
          >
            copy caption
          </button>
          <span className="text-xs text-fg-faint">{msg}</span>
        </div>
      </div>
    </div>,
    document.body,
  );
}

/** Standalone page shown when visiting a shared Wrapped link. */
export function SharedWrapped({ view, onOwn }: { view: WrappedView; onOwn: () => void }) {
  const cardRef = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);

  const download = async () => {
    if (!cardRef.current) return;
    setBusy(true);
    try {
      const dataUrl = await toPng(cardRef.current, {
        pixelRatio: 2,
        cacheBust: true,
        skipFonts: true,
        backgroundColor: "#0a0a0a",
      });
      const a = document.createElement("a");
      a.href = dataUrl;
      a.download = `boxd-wrapped-${view.username}.png`;
      a.click();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-[560px] animate-fade-in px-6 py-14">
      <div className="mb-4 flex items-center justify-between">
        <span className="text-[11px] uppercase tracking-[0.16em] text-fg-faint">wrapped</span>
        <button onClick={onOwn} className="link text-xs">
          analyze your own ↗
        </button>
      </div>

      <WrappedCard view={view} innerRef={cardRef} />

      <div className="mt-4 flex items-center gap-2">
        <button
          onClick={download}
          disabled={busy}
          className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-ink-bg transition-colors hover:bg-accent hover:text-white disabled:opacity-50"
        >
          {busy ? "working…" : "download png"}
        </button>
        <button onClick={onOwn} className="rounded-lg border border-ink-line px-4 py-2 text-xs text-fg-muted transition-colors hover:border-accent/60 hover:text-fg">
          make your own
        </button>
      </div>
    </div>
  );
}
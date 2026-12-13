import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { toPng } from "html-to-image";
import type { AnalyzeResult } from "../types";

function fmt(v: number | null | undefined): string {
  return v == null ? "—" : v.toLocaleString();
}

function WrappedCard({ result, innerRef }: { result: AnalyzeResult; innerRef: React.RefObject<HTMLDivElement> }) {
  const { profile, stats, favorite_films } = result;
  const year = new Date().getFullYear();
  const thisYear =
    stats.watches_by_year.find((y) => y.label === String(year))?.count ??
    profile.this_year ??
    0;

  const poster = (src?: string | null, title?: string) =>
    src ? (
      <img
        src={src}
        alt={title ?? ""}
        className="h-full w-full object-cover"
      />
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
        <span className="text-[10px] uppercase tracking-[0.22em] text-[#5f5f5f]">
          wrapped
        </span>
      </div>

      <div className="mt-8">
        <div className="text-3xl font-semibold tracking-tight">
          {profile.display_name ?? profile.username}
        </div>
        <div className="mt-1 text-sm text-[#8a8a8a]">
          @{profile.username}
          {profile.member_since ? ` · since ${profile.member_since}` : ""}
        </div>
      </div>

      <div className="mt-7">
        <div className="text-6xl font-bold tabular-nums leading-none">
          {fmt(stats.films_watched)}
        </div>
        <div className="mt-2 text-sm text-[#8a8a8a]">films watched</div>
      </div>

      {favorite_films.length > 0 && (
        <div className="mt-7 grid grid-cols-4 gap-2">
          {favorite_films.slice(0, 4).map((f) => (
            <div
              key={f.slug}
              className="aspect-[2/3] overflow-hidden rounded border border-[#1e1e1e] bg-[#141414]"
            >
              {poster(f.poster_url, f.title)}
            </div>
          ))}
        </div>
      )}

      <div className="mt-7 grid grid-cols-4 gap-3 border-y border-[#1e1e1e] py-4">
        {[
          ["avg", stats.avg_rating != null ? `${stats.avg_rating}★` : "—"],
          ["hours", stats.total_hours != null ? fmt(Math.round(stats.total_hours)) : "—"],
          ["liked", fmt(stats.liked_count)],
          ["streak", stats.longest_streak ? `${stats.longest_streak}d` : "—"],
        ].map(([label, value]) => (
          <div key={label}>
            <div className="text-lg font-semibold tabular-nums text-white">{value}</div>
            <div className="text-[9px] uppercase tracking-[0.14em] text-[#5f5f5f]">{label}</div>
          </div>
        ))}
      </div>

      <div className="mt-5 space-y-2 text-sm">
        {[
          ["top genre", stats.top_genres[0]?.label ?? "—"],
          ["top director", stats.top_directors[0]?.label ?? "—"],
          ["top actor", stats.top_actors[0]?.label ?? "—"],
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
          {thisYear} films in {year}
        </span>
      </div>
    </div>
  );
}

export function ShareWrapped({ result }: { result: AnalyzeResult }) {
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
      {open && <WrappedModal result={result} onClose={() => setOpen(false)} />}
    </>
  );
}

function WrappedModal({ result, onClose }: { result: AnalyzeResult; onClose: () => void }) {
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

  const { profile, stats } = result;
  const caption =
    `I've watched ${stats.films_watched.toLocaleString()} films` +
    (stats.avg_rating != null ? ` — avg ${stats.avg_rating}★` : "") +
    (stats.top_genres[0] ? `, mostly ${stats.top_genres[0].label}` : "") +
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
      a.download = `boxd-wrapped-${profile.username}.png`;
      a.click();
      setMsg("image downloaded");
    }
    setBusy(false);
  };

  const copy = async () => {
    setMsg(null);
    try {
      await navigator.clipboard.writeText(caption);
      setMsg("caption copied");
    } catch {
      setMsg("copy failed");
    }
  };

  const share = async () => {
    if (!("share" in navigator)) {
      void download();
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      const dataUrl = await render();
      const file = dataUrl
        ? new File([await (await fetch(dataUrl)).blob()], "boxd-wrapped.png", {
            type: "image/png",
          })
        : null;
      if (file && navigator.canShare?.({ files: [file] })) {
        await navigator.share({ files: [file], title: "my boxd wrapped", text: caption });
      } else {
        await navigator.share({ title: "my boxd wrapped", text: caption });
      }
    } catch {
      setMsg("sharing cancelled");
    }
    setBusy(false);
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center overflow-y-auto overscroll-contain bg-black/80 p-4 backdrop-blur-sm sm:items-center"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="my-auto w-full max-w-[600px] animate-fade-up"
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

        <div className="overflow-x-auto">
          <div className="mx-auto w-[560px] max-w-full">
            <WrappedCard result={result} innerRef={cardRef} />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            onClick={download}
            disabled={busy}
            className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-ink-bg transition-colors hover:bg-accent hover:text-white disabled:opacity-50"
          >
            {busy ? "working…" : "download png"}
          </button>
          <button
            onClick={share}
            disabled={busy}
            className="rounded-lg border border-ink-line px-4 py-2 text-xs text-fg-muted transition-colors hover:border-accent/60 hover:text-fg disabled:opacity-50"
          >
            share ↗
          </button>
          <button
            onClick={copy}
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
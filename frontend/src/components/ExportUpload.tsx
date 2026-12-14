import { useRef, useState } from "react";

/**
 * Upload a Letterboxd data export (ZIP of CSVs). This is the most reliable way
 * to analyze a library: it needs no scraping, so it works even when Letterboxd
 * blocks the server's IP with a Cloudflare challenge.
 */
export function ExportUpload({
  onExport,
  loading,
  compact = false,
}: {
  onExport: (file: File) => void;
  loading: boolean;
  compact?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const pick = (file: File | null | undefined) => {
    if (file && !loading) onExport(file);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        pick(e.dataTransfer.files?.[0]);
      }}
      className={`rounded-xl border border-dashed transition-colors duration-300 ${
        dragging
          ? "border-accent bg-accent/[0.06]"
          : "border-ink-line bg-ink-panel/60 hover:border-ink-line2"
      } ${compact ? "px-4 py-3" : "px-5 py-4"}`}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".zip,.csv,application/zip,text/csv"
        className="hidden"
        onChange={(e) => {
          pick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[13px] text-fg">
            upload your letterboxd export
            <span className="ml-2 rounded bg-ink-panel2 px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-accent">
              most reliable
            </span>
          </div>
          <p className="mt-1 text-xs text-fg-muted">
            letterboxd → settings → data → export → upload the{" "}
            <span className="text-fg-faint">.zip</span> here. covers every film.
          </p>
        </div>
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={loading}
          className="shrink-0 rounded-lg border border-ink-line bg-ink-panel px-3 py-1.5 text-xs text-fg transition-colors duration-300 hover:border-accent/60 hover:text-accent disabled:cursor-not-allowed disabled:opacity-40"
        >
          {loading ? "reading…" : "choose file ↗"}
        </button>
      </div>
    </div>
  );
}

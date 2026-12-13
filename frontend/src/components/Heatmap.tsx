import { useMemo, useState } from "react";
import { Stars } from "./ui";
import type { DayCount, DiaryLog } from "../types";

const CELL = 11;
const GAP = 3;
const COL = CELL + GAP;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];

// blue scale (empty -> most)
const SCALE = ["#141414", "#0d2b45", "#12456f", "#1f6fb2", "#4a9dff"];

function parseDate(s: string): Date {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function iso(d: Date): string {
  const m = `${d.getMonth() + 1}`.padStart(2, "0");
  const day = `${d.getDate()}`.padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

function startOfWeek(d: Date): Date {
  const x = new Date(d);
  x.setDate(x.getDate() - x.getDay());
  return x;
}

function prettyISO(s: string): string {
  const d = parseDate(s);
  return `${WEEKDAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

export function Heatmap({
  days,
  entries = [],
}: {
  days: DayCount[];
  entries?: DiaryLog[];
}) {
  const counts = useMemo(() => new Map(days.map((d) => [d.date, d.count])), [days]);
  const byDate = useMemo(() => {
    const map = new Map<string, DiaryLog[]>();
    for (const e of entries) {
      const arr = map.get(e.date);
      if (arr) arr.push(e);
      else map.set(e.date, [e]);
    }
    return map;
  }, [entries]);

  const years = useMemo(() => {
    const set = new Set(days.map((d) => Number(d.date.slice(0, 4))));
    return [...set].sort((a, b) => b - a);
  }, [days]);

  const [scope, setScope] = useState<string>("last");
  const [selected, setSelected] = useState<string | null>(null);

  if (days.length === 0) {
    return <p className="text-sm text-fg-faint">no diary entries yet.</p>;
  }

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  let start: Date;
  let end: Date;
  if (scope === "last") {
    end = today;
    start = new Date(today);
    start.setDate(start.getDate() - 364);
  } else {
    const y = Number(scope);
    start = new Date(y, 0, 1);
    end = y === today.getFullYear() ? today : new Date(y, 11, 31);
  }

  const gridStart = startOfWeek(start);
  const weeks: Date[][] = [];
  const cur = new Date(gridStart);
  while (cur <= end) {
    const week: Date[] = [];
    for (let i = 0; i < 7; i++) {
      week.push(new Date(cur));
      cur.setDate(cur.getDate() + 1);
    }
    weeks.push(week);
  }

  const inRange = (d: Date) => d >= start && d <= end;
  const maxCount = Math.max(
    1,
    ...days.filter((d) => inRange(parseDate(d.date))).map((d) => d.count),
  );
  const total = days.filter((d) => inRange(parseDate(d.date))).reduce((a, d) => a + d.count, 0);

  const level = (count: number) => {
    if (count <= 0) return 0;
    const t = count / maxCount;
    if (t >= 0.75) return 4;
    if (t >= 0.5) return 3;
    if (t >= 0.25) return 2;
    return 1;
  };

  const monthLabelFor = (weekIdx: number): string => {
    const first = weeks[weekIdx][0];
    if (weekIdx === 0) return MONTHS[first.getMonth()];
    const prev = weeks[weekIdx - 1][0];
    return prev.getMonth() !== first.getMonth() ? MONTHS[first.getMonth()] : "";
  };

  const dayFilms = selected ? byDate.get(selected) ?? [] : [];

  return (
    <div className="animate-fade-in">
      <div className="mb-4 flex items-baseline justify-between gap-2">
        <p className="text-[13px] text-fg-muted">
          <span className="text-fg">{total.toLocaleString()}</span>{" "}
          {scope === "last" ? "films this year" : `in ${scope}`}
        </p>
        <div className="flex flex-wrap items-center gap-1 text-[11px]">
          <button
            onClick={() => {
              setScope("last");
              setSelected(null);
            }}
            className={`rounded px-2 py-0.5 transition-colors ${
              scope === "last" ? "bg-ink-panel2 text-fg" : "text-fg-faint hover:text-fg"
            }`}
          >
            last year
          </button>
          {years.slice(0, 4).map((y) => (
            <button
              key={y}
              onClick={() => {
                setScope(String(y));
                setSelected(null);
              }}
              className={`rounded px-2 py-0.5 transition-colors ${
                scope === String(y) ? "bg-ink-panel2 text-fg" : "text-fg-faint hover:text-fg"
              }`}
            >
              {y}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto pb-1">
        <div className="inline-flex flex-col gap-1">
          <div className="flex" style={{ marginLeft: 26 }}>
            {weeks.map((_, i) => (
              <div key={i} style={{ width: COL }} className="text-[9px] leading-none text-fg-faint">
                {monthLabelFor(i)}
              </div>
            ))}
          </div>
          <div className="flex">
            <div className="mr-1 flex flex-col" style={{ width: 22 }}>
              {[0, 1, 2, 3, 4, 5, 6].map((d) => (
                <div
                  key={d}
                  style={{ height: CELL, marginBottom: GAP }}
                  className="text-right text-[9px] leading-none text-fg-faint"
                >
                  {d === 1 ? "Mon" : d === 3 ? "Wed" : d === 5 ? "Fri" : ""}
                </div>
              ))}
            </div>
            {weeks.map((week, wi) => (
              <div key={wi} className="flex flex-col" style={{ marginRight: GAP }}>
                {week.map((day) => {
                  const key = iso(day);
                  const c = inRange(day) ? counts.get(key) ?? 0 : 0;
                  const future = day > today;
                  const isSel = selected === key;
                  const active = c > 0 && !future && inRange(day);
                  return (
                    <button
                      key={key}
                      type="button"
                      disabled={!active}
                      onClick={() => setSelected(isSel ? null : key)}
                      title={`${c} film${c === 1 ? "" : "s"} on ${key}`}
                      style={{
                        width: CELL,
                        height: CELL,
                        marginBottom: GAP,
                        borderRadius: 2,
                        background: future || !inRange(day) ? "transparent" : SCALE[level(c)],
                        outline: isSel ? "1.5px solid #4a9dff" : "none",
                        outlineOffset: 1,
                      }}
                      className={active ? "cursor-pointer transition-transform hover:scale-125" : ""}
                    />
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-2 flex items-center justify-between text-[10px] text-fg-faint">
        <span>click a day</span>
        <div className="flex items-center gap-1.5">
          <span>less</span>
          {SCALE.map((c) => (
            <span key={c} style={{ background: c, width: 10, height: 10, borderRadius: 2 }} />
          ))}
          <span>more</span>
        </div>
      </div>

      {selected && (
        <div className="mt-5 animate-fade-up border-t border-ink-line pt-4">
          <div className="mb-3 flex items-baseline justify-between">
            <p className="text-[11px] text-fg-faint">{prettyISO(selected)}</p>
            <button
              onClick={() => setSelected(null)}
              className="text-[11px] text-fg-faint transition-colors hover:text-fg"
            >
              close ✕
            </button>
          </div>
          <ul className="space-y-3">
            {dayFilms.map((f, i) => (
              <li key={`${f.slug}-${i}`} className="flex items-center gap-3">
                <a
                  href={f.slug ? `https://letterboxd.com/film/${f.slug}/` : undefined}
                  target="_blank"
                  rel="noreferrer"
                  className="shrink-0"
                >
                  <div className="h-14 w-10 overflow-hidden rounded border border-ink-line bg-ink-panel2">
                    {f.poster_url ? (
                      <img src={f.poster_url} alt={f.title} className="h-full w-full object-cover" loading="lazy" />
                    ) : (
                      <div className="h-full w-full" />
                    )}
                  </div>
                </a>
                <div className="min-w-0">
                  <div className="truncate text-[13px] text-fg">
                    {f.title}
                    {f.year && <span className="text-fg-faint"> ({f.year})</span>}
                  </div>
                  <div className="flex items-center gap-2 text-[11px] text-fg-faint">
                    {f.rating != null && <Stars rating={f.rating} />}
                    {f.rewatch && <span className="text-accent-rust">rewatch</span>}
                    {f.liked && <span className="text-accent-rust">♥</span>}
                  </div>
                </div>
              </li>
            ))}
            {dayFilms.length === 0 && (
              <li className="text-xs text-fg-faint">no films logged on this day.</li>
            )}
          </ul>
        </div>
      )}
    </div>
  );
}

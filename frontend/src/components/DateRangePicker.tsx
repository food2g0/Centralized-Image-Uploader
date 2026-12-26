import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { manilaTodayIso } from "../lib/date";
import { CalendarIcon, ChevronLeftIcon, ChevronRightIcon } from "./icons";
import { IconButton } from "./ui";

const MONTHS = "January February March April May June July August September October November December".split(" ");
const WEEKDAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
const FIRST_YEAR = 2015;
const PANEL_WIDTH = 440;

// Dates are plain YYYY-MM-DD strings throughout. The arithmetic runs in UTC so
// the computer's own time zone can never shift a day.
const parse = (iso: string) => new Date(`${iso}T00:00:00Z`);
const toIso = (d: Date) => d.toISOString().slice(0, 10);
const dayIso = (year: number, month: number, day: number) => toIso(new Date(Date.UTC(year, month, day)));

function addDays(iso: string, days: number): string {
  const d = parse(iso);
  d.setUTCDate(d.getUTCDate() + days);
  return toIso(d);
}

function label(iso: string, withYear = true): string {
  const d = parse(iso);
  const day = `${MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCDate()}`;
  return withYear ? `${day}, ${d.getUTCFullYear()}` : day;
}

function rangeLabel(start: string, end: string): string {
  if (!start && !end) return "Any date";
  if (!end) return `From ${label(start)}`;
  if (!start) return `Until ${label(end)}`;
  if (start === end) return label(start);
  return `${label(start, start.slice(0, 4) !== end.slice(0, 4))} – ${label(end)}`;
}

function presets(today: string): { text: string; start: string; end: string }[] {
  const d = parse(today);
  const [y, m] = [d.getUTCFullYear(), d.getUTCMonth()];
  const yesterday = addDays(today, -1);
  return [
    { text: "Any date", start: "", end: "" },
    { text: "Today", start: today, end: today },
    { text: "Yesterday", start: yesterday, end: yesterday },
    { text: "Last 7 days", start: addDays(today, -6), end: today },
    { text: "Last 30 days", start: addDays(today, -29), end: today },
    { text: "This month", start: dayIso(y, m, 1), end: today },
    { text: "Last month", start: dayIso(y, m - 1, 1), end: dayIso(y, m, 0) },
  ];
}

// One field for a from-to range: common ranges on the left, a calendar on the
// right. The first click picks a single day, a second click stretches it.
export function DateRangePicker({
  start,
  end,
  onChange,
  label: fieldLabel,
  single = false,
  max,
  hideLabel = false,
  className = "",
}: {
  start: string;
  end: string;
  onChange: (start: string, end: string) => void;
  label: string;
  // Pick one day instead of a range.
  single?: boolean;
  // Days after this can't be chosen.
  max?: string;
  hideLabel?: boolean;
  className?: string;
}) {
  const today = manilaTodayIso();
  const id = useId();
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const [alignRight, setAlignRight] = useState(false);
  // The first day of a range that is still being picked.
  const [anchor, setAnchor] = useState<string | null>(null);
  const [month, setMonth] = useState(today.slice(0, 7));
  const [focusDay, setFocusDay] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    function onDown(e: MouseEvent) {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  // Arrow keys can move into a month that has only just been drawn.
  useEffect(() => {
    if (focusDay) root.current?.querySelector<HTMLElement>(`[data-day="${focusDay}"]`)?.focus();
  }, [focusDay, month]);

  function toggle() {
    if (!open) {
      const box = trigger.current?.getBoundingClientRect();
      setAlignRight(!!box && box.left + PANEL_WIDTH > window.innerWidth - 16);
      setMonth((end || start || today).slice(0, 7));
      setAnchor(null);
      setFocusDay(null);
    }
    setOpen((o) => !o);
  }

  function close() {
    setOpen(false);
    trigger.current?.focus();
  }

  function pick(day: string) {
    if (single) {
      onChange(day, day);
      close();
      return;
    }
    if (!anchor) {
      setAnchor(day);
      onChange(day, day);
      return;
    }
    onChange(day < anchor ? day : anchor, day < anchor ? anchor : day);
    close();
  }

  function onGridKey(e: KeyboardEvent) {
    const day = (e.target as HTMLElement).dataset.day;
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
    if (!day || !step) return;
    e.preventDefault();
    const next = addDays(day, step);
    if (max && next > max) return;
    setMonth(next.slice(0, 7));
    setFocusDay(next);
  }

  const [year, monthNumber] = month.split("-").map(Number);
  const monthIndex = monthNumber - 1;
  const days = Array.from({ length: new Date(Date.UTC(year, monthIndex + 1, 0)).getUTCDate() }, (_, i) =>
    dayIso(year, monthIndex, i + 1)
  );
  const lastYear = Math.max(Number(today.slice(0, 4)), year);
  const goTo = (y: number, m: number) => {
    setFocusDay(null);
    setMonth(dayIso(y, m, 1).slice(0, 7));
  };
  // Only one day is reachable with Tab; the arrow keys do the rest.
  const tabDay = [focusDay, end, start, today].find((d) => d && d.startsWith(month)) ?? days[0];
  const selectClass =
    "h-8 rounded-md bg-transparent px-1 text-sm font-semibold hover:bg-slate-100 cursor-pointer";

  return (
    <div
      ref={root}
      className={`relative ${className}`}
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          e.stopPropagation();
          close();
        }
      }}
    >
      <span id={`${id}-label`} className={hideLabel ? "sr-only" : "block text-[13px] font-medium text-slate-700 mb-1.5 dense:mb-1"}>
        {fieldLabel}
      </span>
      <button
        ref={trigger}
        id={`${id}-value`}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-labelledby={`${id}-label ${id}-value`}
        onClick={toggle}
        className={`w-full h-11 dense:h-9 flex items-center gap-2.5 px-3 rounded-xl border bg-white text-sm text-left transition-colors ${
          open ? "border-slate-900" : "border-slate-300 hover:border-slate-400"
        }`}
      >
        <CalendarIcon className="w-4 h-4 shrink-0 text-slate-500" />
        <span className="truncate">{rangeLabel(start, end)}</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={fieldLabel}
          className={`absolute z-30 top-full mt-1.5 max-sm:inset-x-0 sm:w-110 flex max-sm:flex-col bg-white border border-slate-200 rounded-2xl shadow-xl ${
            alignRight ? "sm:right-0" : "sm:left-0"
          }`}
        >
          <div className="sm:w-34 shrink-0 p-2 max-sm:flex max-sm:flex-wrap max-sm:gap-1 max-sm:border-b sm:border-r border-slate-200">
            {presets(today).filter((p) => !single || (p.start && p.start === p.end)).map((p) => {
              const active = p.start === start && p.end === end;
              return (
                <button
                  key={p.text}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    onChange(p.start, p.end);
                    close();
                  }}
                  className={`sm:w-full px-2.5 py-2 rounded-md text-left text-[13px] transition-colors ${
                    active ? "bg-slate-100 font-semibold text-slate-900" : "text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {p.text}
                </button>
              );
            })}
          </div>

          <div className="flex-1 min-w-0 p-3">
            <div className="flex items-center gap-1 mb-2">
              <select
                aria-label="Month"
                value={monthIndex}
                onChange={(e) => goTo(year, Number(e.target.value))}
                className={selectClass}
              >
                {MONTHS.map((m, i) => (
                  <option key={m} value={i}>
                    {m}
                  </option>
                ))}
              </select>
              <select
                aria-label="Year"
                value={year}
                onChange={(e) => goTo(Number(e.target.value), monthIndex)}
                className={selectClass}
              >
                {Array.from({ length: lastYear - Math.min(FIRST_YEAR, year) + 1 }, (_, i) => lastYear - i).map((y) => (
                  <option key={y}>{y}</option>
                ))}
              </select>
              <div className="ml-auto flex">
                <IconButton
                  type="button"
                  label="Previous month"
                  icon={<ChevronLeftIcon />}
                  onClick={() => goTo(year, monthIndex - 1)}
                  className="text-slate-700"
                />
                <IconButton
                  type="button"
                  label="Next month"
                  icon={<ChevronRightIcon />}
                  onClick={() => goTo(year, monthIndex + 1)}
                  className="text-slate-700"
                />
              </div>
            </div>

            <div className="grid grid-cols-7 text-center text-[13px]" onKeyDown={onGridKey}>
              {WEEKDAYS.map((w) => (
                <span key={w} aria-hidden className="h-7 leading-7 text-xs text-slate-500">
                  {w}
                </span>
              ))}
              {days.map((day, i) => {
                const isEnd = day === start || day === end;
                const inside = !!start && !!end && day > start && day < end;
                const joined = !!start && !!end && start !== end;
                return (
                  <div
                    key={day}
                    style={i === 0 ? { gridColumnStart: parse(day).getUTCDay() + 1 } : undefined}
                    className={`my-px ${inside ? "bg-slate-100" : ""} ${
                      joined && day === start ? "bg-linear-to-r from-transparent from-50% to-slate-100 to-50%" : ""
                    } ${joined && day === end ? "bg-linear-to-l from-transparent from-50% to-slate-100 to-50%" : ""}`}
                  >
                    <button
                      type="button"
                      data-day={day}
                      disabled={!!max && day > max}
                      tabIndex={day === tabDay ? 0 : -1}
                      aria-label={label(day)}
                      aria-pressed={isEnd || inside}
                      aria-current={day === today ? "date" : undefined}
                      onClick={() => pick(day)}
                      className={`w-full max-w-9 h-9 dense:h-8 rounded-md transition-colors disabled:opacity-35 disabled:pointer-events-none ${
                        isEnd
                          ? "bg-slate-900 text-white font-semibold"
                          : day === today
                            ? "text-red-600 font-semibold hover:bg-slate-200"
                            : "hover:bg-slate-200"
                      }`}
                    >
                      {i + 1}
                    </button>
                  </div>
                );
              })}
            </div>
            <p className="mt-2 text-xs text-slate-500">
              {single ? "Click the day to check" : anchor ? "Click another day to make a range" : "Click a day to start"}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

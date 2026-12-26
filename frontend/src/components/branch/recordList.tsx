import type { ReactNode } from "react";
import { dayLabel } from "./pageParts";
import { Button, Skeleton } from "../ui";

// Pieces shared by the full-width record lists. Columns follow the width the
// list actually has, not the window: "medium" and "wide" cells only show when
// there is room, and "narrow"/"notWide" text stands in for them below that.
export const wide = "hidden @min-[900px]:table-cell";
export const notWide = "@min-[900px]:hidden";
export const medium = "hidden @min-[560px]:table-cell";
export const narrow = "@min-[560px]:hidden";

export function ListPanel({ children }: { children: ReactNode }) {
  return <div className="flex-1 min-w-0 bg-white border border-slate-200 rounded-2xl overflow-hidden">{children}</div>;
}

export function ListError({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="px-5 py-4 text-sm text-red-600">
      {children}
    </p>
  );
}

export function RecordTable({
  head,
  waiting,
  busy,
  children,
}: {
  // The <th> cells.
  head: ReactNode;
  // Nothing loaded yet: show placeholders.
  waiting: boolean;
  busy: boolean;
  children: ReactNode;
}) {
  return (
    <div className="@container" aria-busy={waiting || busy}>
      <table
        className={`w-full table-fixed text-sm transition-opacity [&_td]:px-3 [&_th]:px-3 [&_tr>:first-child]:pl-5 [&_td]:align-top [&_td]:py-3 dense:[&_tbody_td]:py-2 dense:[&_tbody_th]:py-1 ${
          busy ? "opacity-50" : ""
        }`}
      >
        <thead>
          <tr className="text-left text-[13px] bg-slate-100 [&>th]:py-3.5 dense:[&>th]:py-2 [&>th]:font-semibold">
            {head}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
      {waiting && (
        <div className="px-5 divide-y divide-slate-100">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="py-3">
              <Skeleton className="h-8" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// `rest` holds an empty cell for each other column. A colSpan would keep space
// for the hidden columns on narrow lists.
export function DayRow({ day, rest }: { day: string; rest: ReactNode }) {
  return (
    <tr className="bg-slate-50 border-t border-slate-200">
      <th scope="rowgroup" className="py-2 text-left text-[13px] font-semibold whitespace-nowrap">
        {dayLabel(day)}
      </th>
      {rest}
    </tr>
  );
}

export function ListFooter({ children }: { children: ReactNode }) {
  return (
    <div className="px-5 pb-3.5 dense:pb-2.5 empty:hidden [&>div]:mt-0 border-t border-slate-200 [&>div]:border-0">
      {children}
    </div>
  );
}

export function FilterButtons({
  changed,
  applied,
  onClear,
}: {
  // The form differs from what the list is showing.
  changed: boolean;
  // The list is filtered right now.
  applied: boolean;
  onClear: () => void;
}) {
  return (
    <div className="flex gap-2.5">
      <Button
        type="submit"
        disabled={!changed}
        className="h-11 dense:h-9 flex-1 px-5 disabled:bg-slate-100 disabled:text-slate-500 disabled:opacity-100 disabled:shadow-none"
      >
        Apply
      </Button>
      {(applied || changed) && (
        <Button type="button" variant="outline" className="h-11 dense:h-9" onClick={onClear}>
          Clear
        </Button>
      )}
    </div>
  );
}

export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { key: T; text: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="flex w-full sm:w-auto h-11 dense:h-9 rounded-xl overflow-hidden bg-white border border-slate-300"
    >
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          aria-pressed={value === o.key}
          onClick={() => onChange(o.key)}
          className={`flex-auto px-1.5 sm:px-3.5 -outline-offset-2! text-[13px] font-medium whitespace-nowrap transition-colors ${
            value === o.key ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
          }`}
        >
          {o.text}
        </button>
      ))}
    </div>
  );
}

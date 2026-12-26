import { useState, type FormEvent, type ReactNode } from "react";
import { formatManilaDate, manilaTodayIso } from "../../lib/date";
import { FilterIcon, SearchIcon } from "../icons";
import { inputClass } from "../ui";

// Layout pieces shared by the pages that use the branch-ui look.

export const controlClass = `${inputClass} h-11 dense:h-9 bg-white py-0 disabled:opacity-50`;
export const PAGE_X = "px-4 sm:px-6 xl:px-10 dense:px-6";

export function PageTop({ title, actions }: { title: string; actions?: ReactNode }) {
  return (
    <div className={`${PAGE_X} pt-6 lg:pt-8 pb-5 lg:pb-6 short:pt-4 short:pb-3 dense:pt-4 dense:pb-3 flex flex-wrap items-end justify-between gap-4`}>
      <h1 className="text-[22px] lg:text-[26px] dense:text-xl leading-tight font-semibold tracking-tight">{title}</h1>
      {actions}
    </div>
  );
}

// White band across the top of a page that holds its title and filters.
export function PageBand({ children }: { children: ReactNode }) {
  return <div className="bg-white border-b border-slate-200 mb-4">{children}</div>;
}

export function SearchInput({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}) {
  return (
    <span className="relative block">
      <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
      <input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className={`${controlClass} pl-9`}
      />
    </span>
  );
}

// Wraps the control in its label, so tapping the label focuses the field.
export function Labeled({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <label className={`block min-w-0 ${className}`}>
      <span className="block text-[13px] font-medium text-slate-700 mb-1.5 dense:mb-1">{label}</span>
      {children}
    </label>
  );
}

// Filters stay visible on normal screens. Below 1024px they fold behind a
// button, so the records are not pushed off a small window.
export function FilterForm({
  activeCount,
  onSubmit,
  className,
  children,
}: {
  activeCount: number;
  onSubmit: () => void;
  className: string;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`${PAGE_X} py-4 short:py-3 dense:py-3 border-t border-slate-200`}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="lg:hidden w-full flex items-center gap-2 h-11 dense:h-9 px-4 bg-white border border-slate-200 rounded-2xl text-sm font-medium"
      >
        <FilterIcon className="w-4 h-4 text-slate-500" />
        Filters
        {activeCount > 0 && (
          <span className="rounded-md bg-red-600 px-1.5 text-xs leading-5 text-white">{activeCount}</span>
        )}
        <span className="ml-auto text-slate-500">{open ? "Hide" : "Show"}</span>
      </button>
      <form
        className={`${open ? "max-lg:mt-3" : "max-lg:hidden!"} items-end gap-3 ${className}`}
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          onSubmit();
        }}
      >
        {children}
      </form>
    </div>
  );
}

export function dayLabel(date: string): string {
  if (date === manilaTodayIso()) return "Today";
  return /^\d{4}-\d{2}-\d{2}$/.test(date) ? formatManilaDate(`${date}T00:00:00+08:00`) : date;
}

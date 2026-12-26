import { useEffect, useRef, useState } from "react";
import { SearchIcon } from "./icons";

export function SearchableSelect({
  value,
  onChange,
  options,
  placeholder = "Select...",
  className = "",
  tagged,
  tagLabel = "Not Registered",
}: {
  value: string;
  onChange: (v: string) => void;
  options: string[];
  placeholder?: string;
  className?: string;
  tagged?: Set<string>;
  tagLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const filtered = query ? options.filter((o) => o.toLowerCase().includes(query.toLowerCase())) : options;

  return (
    <div className={`relative ${className}`} ref={ref}>
      <button
        type="button"
        onClick={() => {
          setOpen((o) => !o);
          setQuery("");
        }}
        className="w-full border border-slate-300 rounded-xl px-3 py-1.5 dense:py-[7px] text-sm min-w-[12rem] bg-white flex items-center justify-between gap-2 transition-colors hover:border-slate-400"
      >
        <span className="truncate">{value || placeholder}</span>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.5}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="w-3.5 h-3.5 text-slate-400 shrink-0"
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>

      {open && (
        <div className="absolute z-20 mt-1.5 w-full min-w-[14rem] bg-white border border-slate-200 rounded-xl shadow-lg max-h-72 overflow-hidden flex flex-col">
          <div className="relative border-b border-slate-100">
            <SearchIcon className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search branches..."
              className="w-full pl-8 pr-3 py-2.5 text-sm outline-none"
            />
          </div>
          <div className="overflow-y-auto py-1">
            {filtered.map((o) => (
              <button
                key={o}
                type="button"
                onClick={() => {
                  onChange(o);
                  setOpen(false);
                }}
                className={`w-full flex items-center justify-between gap-2 text-left px-3 py-2 text-sm transition-colors ${
                  o === value ? "bg-red-50 text-red-600 font-semibold" : "text-slate-700 hover:bg-slate-50"
                }`}
              >
                <span className="truncate">{o}</span>
                {tagged?.has(o) && (
                  <span className="shrink-0 text-[10px] font-semibold px-1.5 py-0.5 rounded-pill bg-amber-100 text-amber-700">
                    {tagLabel}
                  </span>
                )}
              </button>
            ))}
            {filtered.length === 0 && <p className="px-3 py-2 text-sm text-slate-400">No matches</p>}
          </div>
        </div>
      )}
    </div>
  );
}

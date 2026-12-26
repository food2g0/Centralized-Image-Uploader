import { useEffect, useRef, useState } from "react";

export function MultiSelect({
  values,
  onChange,
  options,
  placeholder = "All",
  className = "",
}: {
  values: string[];
  onChange: (v: string[]) => void;
  options: string[];
  placeholder?: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  function toggle(o: string) {
    if (values.includes(o)) onChange(values.filter((v) => v !== o));
    else onChange([...values, o]);
  }

  const label =
    values.length === 0 ? placeholder : values.length === 1 ? values[0] : `${values.length} selected`;

  return (
    <div className={`relative ${className}`} ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full border border-slate-300 rounded-xl px-3 py-1.5 dense:py-[7px] text-sm min-w-[12rem] bg-white flex items-center justify-between gap-2 transition-colors hover:border-slate-400"
      >
        <span className="truncate">{label}</span>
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
          <div className="overflow-y-auto py-1">
            {options.map((o) => (
              <button
                key={o}
                type="button"
                onClick={() => toggle(o)}
                className="w-full flex items-center gap-2.5 text-left px-3 py-2 text-sm transition-colors text-slate-700 hover:bg-slate-50"
              >
                <span
                  className={`shrink-0 w-4 h-4 rounded border flex items-center justify-center ${
                    values.includes(o) ? "bg-red-600 border-red-600" : "border-slate-300"
                  }`}
                >
                  {values.includes(o) && (
                    <svg viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth={3} className="w-2.5 h-2.5">
                      <path d="M5 12l5 5L19 7" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  )}
                </span>
                <span className="truncate">{o}</span>
              </button>
            ))}
            {options.length === 0 && <p className="px-3 py-2 text-sm text-slate-400">No options</p>}
          </div>
          {values.length > 0 && (
            <div className="border-t border-slate-100 p-1.5">
              <button
                type="button"
                onClick={() => onChange([])}
                className="w-full text-center text-xs font-semibold text-slate-500 hover:text-red-600 py-1 rounded-lg hover:bg-slate-50 transition-colors"
              >
                Clear all
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

import type { UploadsView } from "../../lib/useUploadsView";
import { GridIcon, ListIcon } from "../icons";

const OPTIONS = [
  { key: "list", label: "List view", text: "List", icon: ListIcon },
  { key: "grid", label: "Grid view", text: "Grid", icon: GridIcon },
] as const;

export function ViewToggle({ view, onChange }: { view: UploadsView; onChange: (view: UploadsView) => void }) {
  return (
    <div
      role="group"
      aria-label="View"
      className="shrink-0 flex h-11 dense:h-9 rounded-xl overflow-hidden bg-white border border-slate-300"
    >
      {OPTIONS.map(({ key, label, text, icon: Icon }) => (
        <button
          key={key}
          type="button"
          aria-label={label}
          title={label}
          aria-pressed={view === key}
          onClick={() => onChange(key)}
          className={`px-3.5 flex items-center justify-center gap-1.5 -outline-offset-2! text-[13px] font-medium transition-colors ${
            view === key ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
          }`}
        >
          <Icon className="w-4 h-4 shrink-0" />
          {text}
        </button>
      ))}
    </div>
  );
}

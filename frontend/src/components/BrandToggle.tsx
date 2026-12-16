import type { Brand } from "../lib/api";
import { StackIcon } from "./icons";

export function BrandToggle({
  brand,
  onChange,
  vertical = false,
  options = ["Brand A", "Brand B"],
}: {
  brand: Brand;
  onChange: (b: Brand) => void;
  vertical?: boolean;
  options?: Brand[];
}) {
  return (
    <div className={`${vertical ? "flex flex-col" : "inline-flex"} rounded-xl bg-white/5 p-1 gap-1`}>
      {options.map((b) => (
        <button
          key={b}
          type="button"
          onClick={() => onChange(b)}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            brand === b ? "bg-red-600 text-white shadow-sm" : "text-slate-400 hover:text-white hover:bg-white/5"
          }`}
        >
          <StackIcon />
          {b}
        </button>
      ))}
    </div>
  );
}

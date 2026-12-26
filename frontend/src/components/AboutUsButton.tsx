import { useNavigate } from "react-router-dom";
import { BuildingIcon } from "./icons";

const DEFAULT_CLASS =
  "w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-slate-400 hover:bg-white/5 hover:text-white transition-colors";

export function AboutUsButton({ className = DEFAULT_CLASS }: { className?: string }) {
  const navigate = useNavigate();
  return (
    <button
      onClick={() => navigate("/about")}
      className={className}
    >
      <BuildingIcon className="w-4 h-4 shrink-0" />
      <span data-label>About Us</span>
    </button>
  );
}

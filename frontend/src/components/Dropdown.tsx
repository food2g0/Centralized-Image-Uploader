import { useEffect, useRef, useState, type ReactNode } from "react";
import { DotsVerticalIcon } from "./icons";

export function Dropdown({
  trigger,
  children,
  open: openProp,
  onOpenChange,
  panelClassName = "",
}: {
  trigger?: ReactNode;
  children: (close: () => void) => ReactNode;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  panelClassName?: string;
}) {
  const [openState, setOpenState] = useState(false);
  const open = openProp ?? openState;
  const setOpen = onOpenChange ?? setOpenState;
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [setOpen]);

  return (
    <div className="relative inline-block text-left" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-700 transition-colors"
        aria-label="Actions"
      >
        {trigger ?? <DotsVerticalIcon className="w-4 h-4" />}
      </button>

      {open && (
        <div
          className={`absolute right-0 z-20 mt-1 bg-white border border-slate-200 rounded-xl shadow-lg ${panelClassName}`}
        >
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  );
}

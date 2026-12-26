import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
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
  const triggerRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  // The panel renders into document.body (fixed position, coordinates
  // computed from the trigger) instead of as a child of whatever
  // scrollable wrapper the trigger sits in (e.g. a table's horizontal-
  // scroll container). Rendering it inline used to make a short/narrow
  // wrapper either clip the panel entirely or force a stray scrollbar
  // just to contain it - a portal escapes that ancestor's overflow rules
  // completely, so the wrapper no longer needs to accommodate it at all.
  const [coords, setCoords] = useState<{ top?: number; bottom?: number; right: number } | null>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      const target = e.target as Node;
      const insideTrigger = triggerRef.current?.contains(target);
      const insidePanel = panelRef.current?.contains(target);
      if (!insideTrigger && !insidePanel) setOpen(false);
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [setOpen]);

  function handleToggle() {
    if (!open && triggerRef.current) {
      const rect = triggerRef.current.getBoundingClientRect();
      const right = window.innerWidth - rect.right;
      const spaceBelow = window.innerHeight - rect.bottom;
      setCoords(
        spaceBelow < 240
          ? { bottom: window.innerHeight - rect.top + 4, right }
          : { top: rect.bottom + 4, right }
      );
    }
    setOpen(!open);
  }

  return (
    <div className="relative inline-block text-left" ref={triggerRef}>
      <button
        type="button"
        onClick={handleToggle}
        className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-700 transition-colors"
        aria-label="Actions"
      >
        {trigger ?? <DotsVerticalIcon className="w-4 h-4" />}
      </button>

      {open &&
        coords &&
        createPortal(
          <div
            ref={panelRef}
            style={{ position: "fixed", top: coords.top, bottom: coords.bottom, right: coords.right }}
            className={`z-50 bg-white border border-slate-200 rounded-xl shadow-lg ${panelClassName}`}
          >
            {children(() => setOpen(false))}
          </div>,
          document.body
        )}
    </div>
  );
}

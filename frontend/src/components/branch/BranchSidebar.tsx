import { useState, type ReactNode, type SyntheticEvent } from "react";
import type { Brand } from "../../lib/api";
import { AboutUsButton } from "../AboutUsButton";
import { ItTicketDeskButton } from "../ItTicketDeskButton";
import { ChevronLeftIcon, LogoutIcon } from "../icons";

const BRANDS: Brand[] = ["Brand A", "Brand B"];
const STORAGE_KEY = "rms_sidebar_collapsed";

// Collapsing only narrows the sidebar and fades the text: every icon keeps its
// position, so nothing jumps. It applies from 768px; phones use the header.
const FADES = "transition-opacity duration-150 md:group-data-collapsed/side:opacity-0";
const ROW =
  "relative w-full flex items-center justify-center md:justify-start gap-2 md:gap-3 px-1 md:pl-[13px] md:pr-2.5 py-2.5 short:md:py-1.5 short:md:group-data-collapsed/side:py-1 rounded-lg font-medium transition-colors [&>svg]:shrink-0 md:[&_svg]:w-[18px] md:[&_svg]:h-[18px]";
const FOOTER_ITEM = `${ROW} text-xs md:text-sm text-slate-300 hover:bg-white/5 hover:text-white disabled:opacity-50 [&>span]:truncate [&>span]:transition-opacity md:group-data-collapsed/side:[&>span]:opacity-0`;

export interface BranchNavItem<T extends string> {
  key: T;
  label: string;
  icon: ReactNode;
  count?: number;
  // Starts a new group: draws a line above this item.
  divider?: boolean;
}

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

// Navigation for the branch, admin and Head Office pages: a collapsible sidebar
// on desktop, a stacked header on phones. The other dashboards keep the shared
// Sidebar.
export function BranchSidebar<T extends string>({
  title,
  subtitle,
  brand,
  brands = BRANDS,
  onBrandChange,
  items,
  active,
  onChange,
  onLogout,
  itDesk = true,
}: {
  title: string;
  subtitle: string;
  brand: Brand;
  brands?: Brand[];
  onBrandChange: (b: Brand) => void;
  items: BranchNavItem<T>[];
  active: T;
  onChange: (key: T) => void;
  onLogout: () => void;
  itDesk?: boolean;
}) {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [tip, setTip] = useState<{ text: string; top: number; left: number } | null>(null);
  // Three across suits short lists on phones; longer ones need the room.
  const phoneCols = items.length > 3 ? "grid-cols-2" : "grid-cols-3";

  function toggleCollapsed() {
    const next = !collapsed;
    setCollapsed(next);
    setTip(null);
    try {
      localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
    } catch {
      // Storage blocked: the choice just isn't remembered.
    }
  }

  // Names the icon under the pointer or keyboard focus while collapsed. Drawn
  // with fixed positioning because the scrolling menu would clip it.
  function showTip(e: SyntheticEvent) {
    const button = (e.target as HTMLElement).closest("button");
    if (!collapsed || !button || !window.matchMedia("(min-width: 48rem)").matches) return setTip(null);
    const box = button.getBoundingClientRect();
    setTip({
      text: button.querySelector("[data-label]")?.textContent ?? "",
      top: box.top + box.height / 2,
      left: box.right + 18,
    });
  }

  return (
    <aside
      data-collapsed={collapsed || undefined}
      className="group/side relative z-20 shrink-0 w-full md:w-58 md:data-collapsed:w-17 bg-ground text-white transition-[width] duration-200 ease-out motion-reduce:transition-none"
    >
      <button
        type="button"
        aria-label={collapsed ? "Expand menu" : "Collapse menu"}
        title={collapsed ? "Expand menu" : "Collapse menu"}
        aria-expanded={!collapsed}
        aria-controls="main-menu"
        onClick={toggleCollapsed}
        className="hidden md:flex absolute z-10 -right-3 top-[30px] short:top-[22px] w-6 h-6 items-center justify-center rounded-full bg-white border border-slate-300 text-slate-700 hover:bg-slate-900 hover:border-slate-900 hover:text-white transition-colors before:absolute before:-inset-2"
      >
        <ChevronLeftIcon className={`w-3.5 h-3.5 transition-transform duration-200 ${collapsed ? "rotate-180" : ""}`} />
      </button>

      <div
        id="main-menu"
        onMouseOver={showTip}
        onMouseLeave={() => setTip(null)}
        onFocus={showTip}
        onBlur={() => setTip(null)}
        onScroll={() => setTip(null)}
        className="h-full flex flex-col px-4 md:px-3 pt-4 pb-2 md:pt-6 md:pb-4 short:md:pt-4 short:md:pb-2 md:overflow-y-auto md:overflow-x-hidden [scrollbar-width:none]"
      >
        <div className="flex items-center gap-3 md:pl-1 md:pr-3">
          <img src="/rms-logo.png" alt="RMS" className="w-9 h-9 max-w-none rounded-lg shrink-0" />
          <div className={`min-w-0 whitespace-nowrap ${FADES}`}>
            <p className="font-semibold leading-tight truncate" title={title}>
              {title}
            </p>
            <p className="text-xs text-slate-400 truncate mt-0.5" title={subtitle}>
              {subtitle}
            </p>
          </div>
        </div>

        <div
          role="group"
          aria-label="Brand"
          className="shrink-0 grid grid-flow-col auto-cols-fr md:group-data-collapsed/side:grid-flow-row gap-0.5 mt-4 mb-3 md:mt-6 md:mb-5 short:md:mt-3 short:md:mb-3 p-[3px] rounded-lg bg-white/8"
        >
          {brands.map((b) => (
            <button
              key={b}
              type="button"
              aria-pressed={brand === b}
              onClick={() => onBrandChange(b)}
              className={`py-1.5 rounded-md text-[13px] font-medium whitespace-nowrap transition-colors ${
                brand === b ? "bg-white text-slate-900" : "text-slate-300 hover:text-white"
              }`}
            >
              <span data-label>
                <span className="md:group-data-collapsed/side:sr-only">Brand </span>
                {b.replace("Brand ", "")}
              </span>
            </button>
          ))}
        </div>

        <nav className={`shrink-0 grid ${phoneCols} md:grid-cols-1 gap-0.5`}>
          {items.map((item) => {
            const isActive = active === item.key;
            return (
              <div key={item.key} className="relative min-w-0">
                {item.divider && <div className="hidden md:block h-px mx-2 my-2 short:my-1 bg-white/10" />}
                <button
                  type="button"
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => onChange(item.key)}
                  className={`${ROW} text-[13px] md:text-sm ${
                    isActive
                      ? "max-md:bg-red-600 md:bg-white/12 text-white"
                      : "text-slate-300 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  {isActive && (
                    <span className="hidden md:block absolute -left-3 inset-y-1.5 w-1 rounded-r-full bg-red-600" />
                  )}
                  <span className="shrink-0">{item.icon}</span>
                  <span data-label className={`truncate ${FADES}`}>
                    {item.label}
                  </span>
                  {!!item.count && (
                    <>
                      <span
                        className={`md:ml-auto shrink-0 rounded-md px-1.5 text-xs font-medium leading-5 md:group-data-collapsed/side:hidden ${
                          isActive ? "max-md:bg-white max-md:text-red-600 md:bg-red-600" : "bg-red-600 text-white"
                        }`}
                      >
                        {item.count}
                      </span>
                      <span
                        className="hidden md:group-data-collapsed/side:block absolute left-[23px] top-0.5 min-w-4 px-1 rounded-full bg-red-600 text-white text-[10px] font-semibold leading-4 text-center"
                      >
                        {item.count > 99 ? "99+" : item.count}
                      </span>
                    </>
                  )}
                </button>
              </div>
            );
          })}
        </nav>

        <div className="shrink-0 mt-2 md:mt-auto md:pt-3">
          <div className="pt-1 md:pt-2 grid grid-flow-col auto-cols-fr md:grid-flow-row border-t border-white/10">
            {itDesk && <ItTicketDeskButton className={FOOTER_ITEM} />}
            <AboutUsButton className={FOOTER_ITEM} />
            <button type="button" onClick={onLogout} className={FOOTER_ITEM}>
              <LogoutIcon className="w-4 h-4 shrink-0" />
              <span data-label>Logout</span>
            </button>
          </div>
        </div>
      </div>

      {collapsed && tip && (
        <div
          aria-hidden
          style={{ top: tip.top, left: tip.left }}
          className="pointer-events-none fixed z-30 -translate-y-1/2 rounded-md bg-slate-900 px-2.5 py-1.5 text-[13px] font-medium text-white whitespace-nowrap shadow-lg"
        >
          {tip.text}
        </div>
      )}
    </aside>
  );
}

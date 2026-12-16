import type { ReactNode } from "react";
import { LogoutIcon } from "./icons";

export interface SidebarNavItem<T extends string> {
  key: T;
  label: string;
  icon: ReactNode;
}

export function Sidebar<T extends string>({
  subtitle,
  roleLabel,
  extra,
  items,
  active,
  onChange,
  onLogout,
  footerExtra,
}: {
  subtitle: ReactNode;
  roleLabel?: string;
  extra?: ReactNode;
  items: SidebarNavItem<T>[];
  active: T;
  onChange: (key: T) => void;
  onLogout: () => void;
  footerExtra?: ReactNode;
}) {
  return (
    <aside className="w-64 shrink-0 bg-[#001427] text-white flex flex-col">
      <div className="px-5 py-5 border-b border-white/10">
        <div className="flex items-center gap-2.5">
          <img src="/rms-logo.png" alt="" className="w-9 h-9 rounded-lg shrink-0 shadow-sm" />
          <div className="min-w-0">
            <h1 className="text-sm font-semibold leading-tight truncate">Record Management</h1>
            {roleLabel && <p className="text-[11px] text-red-400 font-medium">{roleLabel}</p>}
          </div>
        </div>
        <p className="text-xs text-slate-400 mt-3 truncate">{subtitle}</p>
      </div>

      {extra}

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {items.map((item) => {
          const isActive = active === item.key;
          return (
            <button
              key={item.key}
              onClick={() => onChange(item.key)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                isActive
                  ? "bg-white/10 text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.12)]"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }`}
            >
              <span className={`shrink-0 ${isActive ? "text-red-500" : "text-slate-500"}`}>{item.icon}</span>
              <span className="truncate flex-1 text-left">{item.label}</span>
              {isActive && <span className="w-1.5 h-1.5 rounded-full bg-red-500 shrink-0" />}
            </button>
          );
        })}
      </nav>

      <div className="px-3 py-4 border-t border-white/10">
        {footerExtra && (
          <>
            {footerExtra}
            <div className="h-px bg-white/10 my-2" />
          </>
        )}
        <button
          onClick={onLogout}
          className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-slate-400 hover:bg-red-500/10 hover:text-red-400 transition-colors"
        >
          <LogoutIcon className="w-4 h-4" />
          Logout
        </button>
      </div>
    </aside>
  );
}

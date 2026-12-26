import type { ButtonHTMLAttributes, CSSProperties, ReactNode } from "react";
import { Spinner } from "./Spinner";

// --- Button ---

type ButtonVariant = "primary" | "danger" | "secondary" | "ghost" | "outline";
type ButtonSize = "sm" | "md";

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary: "bg-slate-900 hover:opacity-90 text-white shadow-sm shadow-slate-900/10",
  danger: "bg-red-600 hover:bg-red-700 text-white shadow-sm shadow-red-600/20",
  secondary: "bg-slate-100 hover:bg-slate-200 text-slate-700",
  outline: "bg-white hover:bg-slate-50 text-slate-600 border border-slate-200",
  ghost: "bg-transparent hover:bg-slate-100 text-slate-600",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "text-xs px-3 py-1.5 gap-1.5 rounded-lg",
  md: "text-sm px-4 py-2.5 dense:py-2 gap-2 rounded-xl",
};

export function Button({
  variant = "primary",
  size = "md",
  icon,
  loading = false,
  className = "",
  children,
  disabled,
  ...rest
}: {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: ReactNode;
  loading?: boolean;
} & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {loading ? <Spinner size={size === "sm" ? 13 : 15} /> : icon}
      {children}
    </button>
  );
}

export function IconButton({
  icon,
  label,
  tone = "default",
  size = "md",
  className = "",
  ...rest
}: {
  icon: ReactNode;
  label: string;
  tone?: "default" | "danger";
  size?: "sm" | "md";
} & ButtonHTMLAttributes<HTMLButtonElement>) {
  const toneClasses =
    tone === "danger"
      ? "text-slate-400 hover:text-red-600 hover:bg-red-50"
      : "text-slate-400 hover:text-slate-700 hover:bg-slate-100";
  const sizeClasses = size === "sm" ? "w-7 h-7" : "w-8 h-8";
  return (
    <button
      title={label}
      aria-label={label}
      className={`inline-flex items-center justify-center rounded-lg transition-colors ${toneClasses} ${sizeClasses} ${className}`}
      {...rest}
    >
      {icon}
    </button>
  );
}

// --- Card ---

export function Card({
  children,
  className = "",
  padded = true,
}: {
  children: ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <div
      className={`bg-white rounded-2xl border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04),0_1px_12px_-4px_rgba(15,23,42,0.06)] ${
        padded ? "p-6 dense:p-5" : ""
      } ${className}`}
    >
      {children}
    </div>
  );
}

// --- Page header ---

export function PageHeader({
  title,
  description,
  actions,
  badge,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  badge?: ReactNode;
}) {
  return (
    <div className="flex items-start justify-between flex-wrap gap-3">
      <div>
        <div className="flex items-center gap-2.5">
          <h2 className="text-xl font-semibold text-slate-900 tracking-tight">{title}</h2>
          {badge}
        </div>
        {description && <p className="text-sm text-slate-500 mt-0.5">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

// --- Stat card ---

type StatTone = "indigo" | "green" | "red" | "amber" | "slate";

const STAT_TONE_CLASSES: Record<StatTone, { bg: string; icon: string; value: string; label: string }> = {
  indigo: { bg: "bg-indigo-50", icon: "bg-indigo-100 text-indigo-600", value: "text-indigo-700", label: "text-indigo-500" },
  green: { bg: "bg-green-50", icon: "bg-green-100 text-green-600", value: "text-green-700", label: "text-green-600" },
  red: { bg: "bg-red-50", icon: "bg-red-100 text-red-600", value: "text-red-700", label: "text-red-500" },
  amber: { bg: "bg-amber-50", icon: "bg-amber-100 text-amber-600", value: "text-amber-700", label: "text-amber-600" },
  slate: { bg: "bg-slate-50", icon: "bg-slate-200 text-slate-500", value: "text-slate-400", label: "text-slate-400" },
};

export function StatCard({
  label,
  value,
  icon,
  tone = "indigo",
}: {
  label: string;
  value: ReactNode;
  icon?: ReactNode;
  tone?: StatTone;
}) {
  const c = STAT_TONE_CLASSES[tone];
  return (
    <div className={`rounded-2xl p-4 ${c.bg}`}>
      <div className="flex items-center gap-3">
        {icon && <div className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${c.icon}`}>{icon}</div>}
        <div className="min-w-0">
          <p className={`text-[11px] font-semibold uppercase tracking-wide ${c.label}`}>{label}</p>
          <p className={`text-xl font-bold mt-0.5 flex items-center h-6 ${c.value}`}>{value}</p>
        </div>
      </div>
    </div>
  );
}

// --- Badge ---

type BadgeTone = "red" | "green" | "amber" | "slate" | "blue" | "indigo";

const BADGE_TONE_CLASSES: Record<BadgeTone, string> = {
  red: "bg-red-50 text-red-600",
  green: "bg-green-100 text-green-700",
  amber: "bg-amber-100 text-amber-700",
  slate: "bg-slate-100 text-slate-600",
  blue: "bg-blue-50 text-blue-600",
  indigo: "bg-indigo-50 text-indigo-600",
};

export function Badge({ tone = "slate", children }: { tone?: BadgeTone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center text-xs font-semibold px-2.5 py-1 rounded-pill ${BADGE_TONE_CLASSES[tone]}`}>
      {children}
    </span>
  );
}

// --- Empty state ---

export function EmptyState({ icon, title, description }: { icon?: ReactNode; title: string; description?: string }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 text-slate-400">
      {icon && <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mb-3">{icon}</div>}
      <p className="text-sm font-semibold text-slate-500">{title}</p>
      {description && <p className="text-xs text-slate-400 mt-1 max-w-xs">{description}</p>}
    </div>
  );
}

// --- Field (label + input wrapper) ---

export function Field({
  label,
  hint,
  children,
  className = "",
}: {
  label: string;
  hint?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={className}>
      <label className="block text-sm font-medium text-slate-700 mb-1">
        {label} {hint}
      </label>
      {children}
    </div>
  );
}

export const inputClass =
  "w-full border border-slate-300 rounded-xl px-3 py-2.5 dense:py-[7px] dense:[&:is(input,select)]:h-9 text-sm transition-colors focus:outline-none focus:ring-2 focus:ring-red-500/30 focus:border-red-500";

// --- Pagination ---

export function Pagination({
  page,
  totalPages,
  onChange,
  summary,
}: {
  page: number;
  totalPages: number;
  onChange: (page: number) => void;
  summary?: ReactNode;
}) {
  if (totalPages <= 1) return null;
  return (
    <div className="flex items-center justify-between mt-4 pt-3 border-t border-slate-100">
      {summary ? <p className="text-xs text-slate-400">{summary}</p> : <span />}
      <div className="flex items-center gap-2">
        <button
          onClick={() => onChange(Math.max(1, page - 1))}
          disabled={page === 1}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 border border-slate-200 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors"
        >
          Prev
        </button>
        <span className="text-xs text-slate-500 font-medium">
          Page {page} of {totalPages}
        </span>
        <button
          onClick={() => onChange(Math.min(totalPages, page + 1))}
          disabled={page === totalPages}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 border border-slate-200 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors"
        >
          Next
        </button>
      </div>
    </div>
  );
}

// --- Cursor pagination (Prev/Next only - no jump-to-page, since total
// pages isn't knowable without reading the whole filtered result set) ---

export function CursorPagination({
  page,
  canPrev,
  hasMore,
  onPrev,
  onNext,
  summary,
  loading,
}: {
  page: number;
  canPrev: boolean;
  hasMore: boolean;
  onPrev: () => void;
  onNext: () => void;
  summary?: ReactNode;
  // Disables Prev/Next while a page fetch is in flight - without this, a
  // user spamming Next before the previous page loads pushes the same
  // stale cursor onto the stack more than once (each click reads the
  // still-not-yet-updated `data.next_cursor`), desyncing the page number
  // shown from the data actually displayed.
  loading?: boolean;
}) {
  if (page === 1 && !hasMore) return null;
  return (
    <div className="flex items-center justify-between mt-4 pt-3 border-t border-slate-100">
      {summary ? <p className="text-xs text-slate-400">{summary}</p> : <span />}
      <div className="flex items-center gap-2">
        <button
          onClick={onPrev}
          disabled={!canPrev || loading}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 border border-slate-200 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors"
        >
          Prev
        </button>
        <span className="text-xs text-slate-500 font-medium">Page {page}</span>
        <button
          onClick={onNext}
          disabled={!hasMore || loading}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 border border-slate-200 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors"
        >
          Next
        </button>
      </div>
    </div>
  );
}

// --- Skeleton loaders - shaped to match the real content they stand in
// for (table rows, upload cards, stat tiles), not a generic spinner, so
// the page's layout doesn't jump once data arrives. ---

export function Skeleton({ className = "", style }: { className?: string; style?: CSSProperties }) {
  return <div className={`animate-pulse rounded-md bg-slate-200/80 ${className}`} style={style} />;
}

// Deterministic (not random) varied widths so rows don't look like a
// uniform grid of identical bars - stable across re-renders.
const SKELETON_WIDTHS = [85, 60, 95, 70, 50, 80, 65, 90];

export function TableSkeleton({ columns, rows = 6 }: { columns: number; rows?: number }) {
  return (
    <>
      {Array.from({ length: rows }).map((_, r) => (
        <tr key={r} className="border-b border-slate-100 last:border-0">
          {Array.from({ length: columns }).map((_, c) => (
            <td key={c} className="py-3">
              <Skeleton className="h-4" style={{ width: `${SKELETON_WIDTHS[(r * columns + c) % SKELETON_WIDTHS.length]}%` }} />
            </td>
          ))}
        </tr>
      ))}
    </>
  );
}

// Matches the "card with a thumbnail, a title, a row of meta fields, and
// an optional badge pill" shape used by Uploads, Head Office Uploads and
// similar upload-card lists.
export function UploadCardSkeleton({
  rows = 4,
  thumbnailSize = 64,
  showBadge = true,
  metaCount = 4,
}: {
  rows?: number;
  thumbnailSize?: number;
  showBadge?: boolean;
  metaCount?: number;
}) {
  const metaWidths = [70, 95, 60, 105, 80];
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04)] p-4 flex items-center gap-4"
        >
          <Skeleton className="shrink-0 rounded-xl" style={{ width: thumbnailSize, height: thumbnailSize }} />
          <div className="flex-1 min-w-0 space-y-2.5">
            <Skeleton className="h-4" style={{ width: "40%" }} />
            <div className="flex flex-wrap gap-x-5 gap-y-1.5">
              {Array.from({ length: metaCount }).map((_, j) => (
                <Skeleton key={j} className="h-3" style={{ width: metaWidths[(i + j) % metaWidths.length] }} />
              ))}
            </div>
            {showBadge && <Skeleton className="h-5 rounded-full" style={{ width: 96 }} />}
          </div>
        </div>
      ))}
    </div>
  );
}

// Matches a Memo Board card: icon box, title, one description line, footer row.
export function MemoCardSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="border border-slate-200 rounded-xl p-4">
          <div className="flex items-start gap-3">
            <Skeleton className="w-8 h-8 rounded-lg shrink-0" />
            <div className="flex-1 min-w-0 space-y-2">
              <Skeleton className="h-4" style={{ width: "45%" }} />
              <Skeleton className="h-3" style={{ width: "75%" }} />
            </div>
          </div>
          <div className="flex items-center justify-between mt-3 pl-11">
            <Skeleton className="h-3" style={{ width: 70 }} />
            <Skeleton className="h-3" style={{ width: 90 }} />
          </div>
        </div>
      ))}
    </div>
  );
}

// Matches the 3-tile stat row (Branch Activity's Total/Active/Missing tiles).
export function StatCardsSkeleton({ count = 3 }: { count?: number }) {
  return (
    <div className="grid gap-4" style={{ gridTemplateColumns: `repeat(${count}, minmax(0, 1fr))` }}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="rounded-xl p-4 bg-slate-50 text-center space-y-2">
          <Skeleton className="h-3 mx-auto" style={{ width: 90 }} />
          <Skeleton className="h-6 mx-auto" style={{ width: 48 }} />
        </div>
      ))}
    </div>
  );
}

// Matches the shared app shell (dark sidebar + light content area) every
// dashboard uses - shown while we're still waiting on /auth/me and don't
// yet know which dashboard (and which tab's content) is about to render.
export function AppShellSkeleton() {
  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="hidden md:flex w-56 xl:w-64 shrink-0 bg-[#001427] flex-col">
        <div className="px-5 py-5 border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-white/10 animate-pulse shrink-0" />
            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="h-3.5 rounded bg-white/10 animate-pulse" style={{ width: "75%" }} />
              <div className="h-2.5 rounded bg-white/10 animate-pulse" style={{ width: "45%" }} />
            </div>
          </div>
        </div>
        <nav className="flex-1 px-3 py-4 space-y-1.5">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-9 rounded-xl bg-white/5 animate-pulse" />
          ))}
        </nav>
      </aside>
      <main className="flex-1 min-w-0 p-4 sm:p-6 xl:p-8">
        <div className="max-w-5xl mx-auto space-y-5">
          <Skeleton className="h-6" style={{ width: 180 }} />
          <div className="bg-white rounded-2xl border border-slate-200/80 p-6 space-y-3">
            <Skeleton className="h-4" style={{ width: "25%" }} />
            <Skeleton className="h-4" style={{ width: "55%" }} />
            <Skeleton className="h-4" style={{ width: "40%" }} />
          </div>
        </div>
      </main>
    </div>
  );
}

// --- Modal shell ---

export function Modal({
  onClose,
  children,
  wide = false,
}: {
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 backdrop-blur-[2px] px-4"
      onClick={onClose}
    >
      <div
        className={`bg-white rounded-2xl shadow-2xl w-full ${wide ? "max-w-md" : "max-w-sm"} max-h-[90vh] overflow-y-auto`}
        onClick={(e) => e.stopPropagation()}
      >
        {children}
      </div>
    </div>
  );
}

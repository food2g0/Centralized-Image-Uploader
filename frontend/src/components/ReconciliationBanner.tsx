import { useEffect, useState } from "react";
import { getReconciliationStatus, type Brand, type ReconciliationStatus } from "../lib/api";
import { manilaTodayIso } from "../lib/date";
import { Spinner } from "./Spinner";
import { AlertIcon, CheckIcon } from "./icons";

// Brand B only - shows whether the given date's typed-in Lotes values
// reconcile with what's actually encoded in ORS, so branch/admin staff know
// right away instead of only finding out when someone downloads the Excel
// report. `date` defaults to today, but callers working against a specific
// date (e.g. the upload form, which can be backdated) should pass it
// explicitly - otherwise this always checks today regardless of what date
// is actually being worked on.
// `wide` puts the mismatch details beside the title instead of under it.
export function ReconciliationBanner({
  branch,
  brand,
  date,
  wide = false,
}: {
  branch: string;
  brand: Brand;
  date?: string;
  wide?: boolean;
}) {
  const [status, setStatus] = useState<ReconciliationStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const checkDate = date || manilaTodayIso();
  const isToday = checkDate === manilaTodayIso();
  const dateLabel = isToday ? "today" : checkDate;

  useEffect(() => {
    if (brand !== "Brand B" || !branch || !checkDate) {
      setStatus(null);
      return;
    }
    setLoading(true);
    getReconciliationStatus({ branch, date: checkDate, brand })
      .then(setStatus)
      .catch(() => setStatus(null))
      .finally(() => setLoading(false));
  }, [branch, brand, checkDate]);

  if (brand !== "Brand B") return null;

  if (loading) {
    return (
      <div className="flex items-center gap-2 text-sm text-slate-400 px-1">
        <Spinner size={16} />
        Checking {dateLabel}'s Lotes against ORS...
      </div>
    );
  }

  if (!status || !status.checked) return null;

  if (!status.reachable) {
    return (
      <div className="bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-sm text-slate-500">
        Could not verify {dateLabel}'s Lotes against ORS right now.
      </div>
    );
  }

  if (status.items.length === 0) {
    return (
      <div className="bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-sm text-slate-500">
        No Brand B transactions to verify against ORS for {dateLabel}.
      </div>
    );
  }

  if (!status.has_mismatch) {
    return (
      <div className="bg-green-50 border border-green-200 rounded-xl px-4 py-3 flex items-center gap-2.5">
        <span className="w-6 h-6 rounded-full bg-green-100 text-green-600 flex items-center justify-center shrink-0">
          <CheckIcon className="w-3.5 h-3.5" />
        </span>
        <span className="text-sm font-semibold text-green-700">
          {isToday ? "Today's" : `${checkDate}'s`} Lotes match ORS
        </span>
      </div>
    );
  }

  const mismatches = status.items.filter((i) => !i.match);
  return (
    <div
      className={`bg-red-50 border border-red-200 rounded-xl px-4 py-3 ${
        wide ? "sm:flex items-center justify-between gap-6" : ""
      }`}
    >
      <div className={`flex items-center gap-2.5 ${wide ? "mb-1.5 sm:mb-0" : "mb-1.5"}`}>
        <AlertIcon className="w-5 h-5 text-red-600 shrink-0" />
        <span className="text-sm font-semibold text-red-700">
          {mismatches.length} Lotes mismatch{mismatches.length > 1 ? "es" : ""} vs ORS for {dateLabel}
        </span>
      </div>
      <ul
        className={
          wide
            ? "text-sm text-red-700 ml-7.5 sm:ml-0 sm:text-right"
            : "text-xs text-red-600 space-y-0.5 ml-8 list-disc"
        }
      >
        {mismatches.map((m) => (
          <li key={m.type}>
            {m.type}: RMS sum {m.rms_sum} vs ORS {m.ors_count}
          </li>
        ))}
      </ul>
    </div>
  );
}

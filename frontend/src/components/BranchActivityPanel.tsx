import { useEffect, useMemo, useState } from "react";
import { getBranchActivity, type Brand, type BranchActivity, type BranchActivityItem } from "../lib/api";
import { formatManilaDate, manilaTodayIso as todayIso } from "../lib/date";
import { Spinner } from "./Spinner";
import { Skeleton, StatCardsSkeleton, TableSkeleton } from "./ui";

const PAGE_SIZE = 20;

function formatPretty(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  return d.toLocaleDateString(undefined, { weekday: "short", year: "numeric", month: "short", day: "numeric" });
}

export function BranchActivityPanel({ brand }: { brand?: Brand }) {
  const [date, setDate] = useState(todayIso());
  const [showAll, setShowAll] = useState(false);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<BranchActivity | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getBranchActivity({ date, brand })
      .then(setData)
      .catch(() => setError("Could not load branch activity"))
      .finally(() => setLoading(false));
  }, [date, brand]);

  useEffect(() => {
    setPage(1);
  }, [date, showAll, search]);

  const missingBranches = useMemo(() => {
    if (!data) return [];
    return data.branches.filter((b) => b.inactive);
  }, [data]);

  const visibleBranches = useMemo(() => {
    if (!data) return [];
    const q = search.trim().toLowerCase();
    return data.branches
      .filter((b) => showAll || b.inactive)
      .filter(
        q === ""
          ? () => true
          : (b) =>
              b.branch.toLowerCase().includes(q) ||
              b.corporations.some((c) => c.toLowerCase().includes(q))
      );
  }, [data, showAll, search]);

  const totalPages = Math.max(1, Math.ceil(visibleBranches.length / PAGE_SIZE));
  const pagedBranches = visibleBranches.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const isToday = date === todayIso();
  const missingLabel = isToday ? "No Upload Today" : `No Upload on ${formatPretty(date)}`;

  function severity(b: BranchActivityItem): { label: string; className: string } {
    if (b.uploaded_on_date) return { label: "Uploaded", className: "bg-green-100 text-green-700" };
    if (b.days_inactive === null) return { label: "Never uploaded", className: "bg-slate-800 text-white" };
    return { label: `Last: ${b.days_inactive}d ago`, className: "bg-red-100 text-red-700" };
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h2 className="text-lg font-bold text-slate-900">Branch Activity Monitor</h2>
        <div className="flex items-center gap-2">
          {loading && <Spinner size={16} className="text-slate-400" />}
          <span className="text-xs text-slate-500">Checking</span>
          <input
            type="date"
            value={date}
            max={todayIso()}
            onChange={(e) => e.target.value && setDate(e.target.value)}
            className="border border-slate-300 rounded-lg px-3 py-1.5 text-sm bg-white"
          />
          {!isToday && (
            <button
              onClick={() => setDate(todayIso())}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 border border-slate-200 hover:bg-slate-50"
            >
              Today
            </button>
          )}
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {!data && loading && (
        <>
          <StatCardsSkeleton count={3} />
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4">
            <Skeleton className="h-4" style={{ width: "60%" }} />
          </div>
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-6">
            <Skeleton className="h-3 mb-4" style={{ width: 160 }} />
            <table className="w-full text-sm dense:[&_tbody_td]:py-1.5">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2">Branch</th>
                  <th className="py-2">Corporation</th>
                  <th className="py-2">Last Upload</th>
                  <th className="py-2 text-right">Status</th>
                </tr>
              </thead>
              <tbody>
                <TableSkeleton columns={4} />
              </tbody>
            </table>
          </div>
        </>
      )}

      {data && (
        <>
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-indigo-50 rounded-xl p-4 text-center">
              <p className="text-xs font-semibold text-indigo-500 uppercase tracking-wide">Total Branches</p>
              <p className="text-2xl font-bold text-indigo-700 mt-1">{data.total_branches}</p>
            </div>
            <div className="bg-green-50 rounded-xl p-4 text-center">
              <p className="text-xs font-semibold text-green-600 uppercase tracking-wide">Active</p>
              <p className="text-2xl font-bold text-green-700 mt-1">
                {data.total_branches - missingBranches.length}
              </p>
            </div>
            <div className={`rounded-xl p-4 text-center ${missingBranches.length > 0 ? "bg-red-50" : "bg-slate-50"}`}>
              <p
                className={`text-xs font-semibold uppercase tracking-wide ${
                  missingBranches.length > 0 ? "text-red-500" : "text-slate-400"
                }`}
              >
                {isToday ? "No Upload Today" : "No Upload That Day"}
              </p>
              <p className={`text-2xl font-bold mt-1 ${missingBranches.length > 0 ? "text-red-700" : "text-slate-400"}`}>
                {missingBranches.length}
              </p>
            </div>
          </div>

          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 flex flex-wrap gap-3 items-center justify-between">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search branch or corporation..."
              className="border border-slate-300 rounded-lg px-3 py-1.5 text-sm flex-1 min-w-[12rem]"
            />
            <label className="flex items-center gap-2 text-sm text-slate-600 select-none cursor-pointer whitespace-nowrap">
              <input
                type="checkbox"
                checked={showAll}
                onChange={(e) => setShowAll(e.target.checked)}
                className="w-4 h-4 accent-red-600"
              />
              Show all branches
            </label>
          </div>

          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-6">
            <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-3">
              {showAll ? `All Branches (${visibleBranches.length})` : `${missingLabel} (${visibleBranches.length})`}
            </h3>
            <div className="table-fit">
              <table className="w-full text-sm dense:[&_tbody_td]:py-1.5">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2">Branch</th>
                    <th className="py-2">Corporation</th>
                    <th className="py-2">Last Upload</th>
                    <th className="py-2 text-right">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedBranches.map((b) => {
                    const sev = severity(b);
                    return (
                      <tr key={b.branch} className="border-b border-slate-100 last:border-0">
                        <td data-label="Branch" className="py-2 text-slate-900 font-medium">{b.branch}</td>
                        <td data-label="Corporation" className="py-2 text-slate-600">{b.corporations.join(", ") || "—"}</td>
                        <td data-label="Last Upload" className="py-2 text-slate-600">
                          {b.last_upload ? formatManilaDate(b.last_upload) : "—"}
                        </td>
                        <td data-label="Status" className="py-2 text-right">
                          <span className={`text-xs font-semibold px-2.5 py-1 rounded-pill ${sev.className}`}>
                            {sev.label}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                  {visibleBranches.length === 0 && (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-slate-400">
                        {showAll ? "No branches found." : "No missing branches — everything's up to date."}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {visibleBranches.length > 0 && totalPages > 1 && (
              <div className="flex items-center justify-between mt-4 pt-3 border-t border-slate-100">
                <p className="text-xs text-slate-400">
                  Showing {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, visibleBranches.length)} of{" "}
                  {visibleBranches.length}
                </p>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="px-3 py-1 rounded-md text-xs font-semibold text-slate-600 border border-slate-200 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50"
                  >
                    Prev
                  </button>
                  <span className="text-xs text-slate-500">
                    Page {page} of {totalPages}
                  </span>
                  <button
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    disabled={page === totalPages}
                    className="px-3 py-1 rounded-md text-xs font-semibold text-slate-600 border border-slate-200 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}

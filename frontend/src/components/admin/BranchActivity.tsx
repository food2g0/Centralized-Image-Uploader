import { useEffect, useState } from "react";
import { getBranchActivity, type Brand, type BranchActivity as Activity, type BranchActivityItem } from "../../lib/api";
import { formatManilaDate, manilaTodayIso } from "../../lib/date";
import { PAGE_X, PageBand, PageTop, SearchInput, dayLabel } from "../branch/pageParts";
import { ListError, ListFooter, ListPanel, RecordTable, Segmented, medium, notWide, wide } from "../branch/recordList";
import { DateRangePicker } from "../DateRangePicker";
import { ActivityIcon } from "../icons";
import { Badge, EmptyState, Pagination } from "../ui";

const PAGE_SIZE = 20;

function StatusBadge({ item }: { item: BranchActivityItem }) {
  if (item.uploaded_on_date) return <Badge tone="green">Uploaded</Badge>;
  if (item.days_inactive === null) return <Badge tone="slate">Never uploaded</Badge>;
  return <Badge tone="red">No upload</Badge>;
}

function lastUpload(item: BranchActivityItem): string {
  if (!item.last_upload) return "None yet";
  const days = item.days_inactive ?? 0;
  const ago = days > 0 ? `, ${days} ${days === 1 ? "day" : "days"} ago` : "";
  return `${formatManilaDate(item.last_upload)}${ago}`;
}

// Which branches uploaded on a chosen day. The whole list arrives in one
// request, so searching and switching views here costs nothing extra.
export function BranchActivity({ brand }: { brand: Brand }) {
  const [date, setDate] = useState(manilaTodayIso());
  const [view, setView] = useState<"missing" | "all">("missing");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Activity | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stale = false;
    setLoading(true);
    setError(null);
    getBranchActivity({ date, brand })
      .then((result) => !stale && setData(result))
      .catch(() => {
        if (stale) return;
        // Never leave another day's result under this date.
        setData(null);
        setError("Could not load branch activity");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [date, brand]);

  useEffect(() => setPage(1), [date, brand, view, search]);

  const all = data?.branches ?? [];
  const missing = all.filter((b) => b.inactive);
  const uploaded = all.length - missing.length;
  const q = search.trim().toLowerCase();
  const visible = (view === "all" ? all : missing).filter(
    (b) => !q || b.branch.toLowerCase().includes(q) || b.corporations.some((c) => c.toLowerCase().includes(q))
  );
  const shown = visible.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const day = date === manilaTodayIso() ? "today" : `on ${dayLabel(date)}`;

  return (
    <div className="pb-8">
      <PageBand>
        <PageTop
          title="Branch Activity"
          actions={
            <DateRangePicker
              single
              hideLabel
              label="Day to check"
              max={manilaTodayIso()}
              start={date}
              end={date}
              onChange={setDate}
              className="w-full sm:w-48"
            />
          }
        />
        <div className={`${PAGE_X} py-4 dense:py-3 border-t border-slate-200 flex flex-wrap items-center gap-3`}>
          <div className="w-full sm:w-auto sm:flex-1">
            <SearchInput value={search} onChange={setSearch} placeholder="Search branch or corporation" />
          </div>
          <Segmented
            label="Branches to show"
            value={view}
            onChange={setView}
            options={[
              { key: "missing", text: data ? `No upload (${missing.length})` : "No upload" },
              { key: "all", text: data ? `All branches (${all.length})` : "All branches" },
            ]}
          />
        </div>
      </PageBand>

      <div className={PAGE_X}>
        {data && all.length > 0 && (
          <div className={`mb-4 transition-opacity ${loading ? "opacity-50" : ""}`}>
            <p className="text-sm text-slate-600">
              <span className="text-xl font-semibold text-slate-900">{uploaded}</span> of {all.length} branches uploaded{" "}
              {day}
            </p>
            <div className="mt-2 h-1.5 rounded-sm bg-slate-200 overflow-hidden">
              <div className="h-full bg-slate-900" style={{ width: `${(uploaded / all.length) * 100}%` }} />
            </div>
          </div>
        )}
        <ListPanel>
          {error ? (
            <ListError>{error}</ListError>
          ) : (
            <>
              <RecordTable
                waiting={!data}
                busy={loading && !!data}
                head={
                  <>
                    <th className="@min-[900px]:w-[26%]">Branch</th>
                    <th className={wide}>Corporation</th>
                    <th className={`${medium} w-60`}>Last upload</th>
                    <th className="w-40">Status</th>
                  </>
                }
              >
                {shown.map((b) => (
                  <tr key={b.branch} className="border-t border-slate-100">
                    <td>
                      <span className="block font-medium break-words">{b.branch}</span>
                      <span className={`block mt-0.5 text-xs text-slate-500 break-words ${notWide}`}>
                        {b.corporations.join(", ")}
                      </span>
                      <span className="block mt-0.5 text-xs text-slate-500 @min-[560px]:hidden">
                        Last upload: {lastUpload(b)}
                      </span>
                    </td>
                    <td className={`text-slate-600 break-words ${wide}`}>{b.corporations.join(", ")}</td>
                    <td className={`text-slate-600 ${medium}`}>{lastUpload(b)}</td>
                    <td className="whitespace-nowrap">
                      <StatusBadge item={b} />
                    </td>
                  </tr>
                ))}
              </RecordTable>
              {data && visible.length === 0 && (
                <EmptyState
                  icon={<ActivityIcon className="w-5 h-5 text-slate-500" />}
                  title={
                    q
                      ? "No branches match your search"
                      : all.length === 0
                        ? `No ${brand} branches in your group`
                        : `Every branch uploaded ${day}`
                  }
                />
              )}
              <ListFooter>
                <Pagination
                  page={page}
                  totalPages={Math.ceil(visible.length / PAGE_SIZE)}
                  onChange={setPage}
                  summary={`Showing ${(page - 1) * PAGE_SIZE + 1} to ${Math.min(page * PAGE_SIZE, visible.length)} of ${visible.length}`}
                />
              </ListFooter>
            </>
          )}
        </ListPanel>
      </div>
    </div>
  );
}

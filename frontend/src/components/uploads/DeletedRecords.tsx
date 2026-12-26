import { Fragment, useEffect, useState } from "react";
import {
  getVisibleTransactionTypes,
  listDeletedUploads,
  listVisibleBranches,
  type Brand,
  type DeletedUploadRecord,
  type DeletedUploadsPage,
} from "../../lib/api";
import { useCursorPagination } from "../../lib/cursorPagination";
import { formatManilaDateTime, manilaDateIso } from "../../lib/date";
import { FilterForm, Labeled, PAGE_X, PageBand, PageTop, SearchInput, dayLabel } from "../branch/pageParts";
import { DateRangePicker } from "../DateRangePicker";
import { TrashIcon } from "../icons";
import { MultiSelect } from "../MultiSelect";
import { RiskBadge } from "../RiskBadge";
import { SearchableSelect } from "../SearchableSelect";
import { Spinner } from "../Spinner";
import { Button, CursorPagination, EmptyState, Skeleton } from "../ui";
import { Detail, UploadViewer } from "./UploadViewer";

const ALL_BRANCHES = "All branches";

interface Filters {
  transactionTypes: string[];
  search: string;
  startDate: string;
  endDate: string;
}
const EMPTY_FILTERS: Filters = { transactionTypes: [], search: "", startDate: "", endDate: "" };
const filterKey = (f: Filters) => JSON.stringify([f.transactionTypes, f.search, f.startDate, f.endDate]);

const sourceLabel = (u: DeletedUploadRecord) =>
  u.deletion_source === "delete_request" ? "Requested by the branch" : "Deleted directly";
const deletedBy = (u: DeletedUploadRecord) => u.deleted_by_display_name || u.deleted_by;

// What was removed, by whom and why. The photo itself is gone; only the
// record's details are kept.
export function DeletedRecords({ brand }: { brand: Brand }) {
  const [branches, setBranches] = useState<string[]>([]);
  const [branch, setBranch] = useState("");
  const [branchesLoading, setBranchesLoading] = useState(true);
  const [types, setTypes] = useState<string[]>([]);
  // Filters only run on Apply: each run is a paid database query.
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(`${branch}|${brand}|${filterKey(applied)}`);
  const [data, setData] = useState<DeletedUploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    let stale = false;
    setBranchesLoading(true);
    listVisibleBranches(brand)
      .then((list) => {
        if (stale) return;
        setBranches(list);
        setBranch((current) => (list.includes(current) ? current : ""));
      })
      // The records still load; only the branch menu is missing.
      .catch(() => !stale && setBranches([]))
      .finally(() => !stale && setBranchesLoading(false));
    getVisibleTransactionTypes(brand)
      .then((res) => !stale && setTypes(res.types))
      .catch(() => {});
    setDraft(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
    return () => {
      stale = true;
    };
  }, [brand]);

  useEffect(() => {
    // A slow answer for the previous choice must not replace the current one.
    let stale = false;
    setOpenId(null);
    setError(null);
    setLoading(true);
    listDeletedUploads({
      branch: branch || undefined,
      brand,
      transaction_type: applied.transactionTypes.length ? applied.transactionTypes.join(",") : undefined,
      search: applied.search || undefined,
      start_date: applied.startDate || undefined,
      end_date: applied.endDate || undefined,
      cursor,
      page_size: 10,
    })
      .then((page) => !stale && setData(page))
      .catch(() => {
        if (stale) return;
        setData(null);
        setError("Could not load deleted records");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [branch, brand, applied, cursor]);

  const items = data?.items ?? [];
  const openIndex = items.findIndex((u) => u.doc_id === openId);
  const open: DeletedUploadRecord | undefined = items[openIndex];
  const filtersApplied = filterKey(applied) !== filterKey(EMPTY_FILTERS);
  const filtersChanged = filterKey(draft) !== filterKey(applied);

  const wide = "hidden @min-[900px]:table-cell";
  const notWide = "@min-[900px]:hidden";
  const medium = "hidden @min-[560px]:table-cell";
  const narrow = "@min-[560px]:hidden";
  // Fills out rows with one real cell. A colSpan would keep space for the
  // hidden columns on narrow lists.
  const otherColumns = (
    <>
      <td className={wide} />
      <td className={medium} />
      <td className={wide} />
    </>
  );

  return (
    <div className="pb-8">
      <PageBand>
        <PageTop
          title="Deleted Records"
          actions={
            branchesLoading ? (
              <div className="flex items-center gap-2 h-11 dense:h-9 text-slate-500 text-sm">
                <Spinner size={16} />
                Loading branches...
              </div>
            ) : (
              <SearchableSelect
                value={branch || ALL_BRANCHES}
                onChange={(b) => setBranch(b === ALL_BRANCHES ? "" : b)}
                options={[ALL_BRANCHES, ...branches]}
                placeholder={ALL_BRANCHES}
                className="w-full sm:w-64 [&>button]:h-11 dense:[&>button]:h-9 [&>button]:font-medium"
              />
            )
          }
        />

        <FilterForm
          activeCount={[applied.transactionTypes.length, applied.search, applied.startDate || applied.endDate].filter(Boolean).length}
          className="grid sm:flex sm:flex-wrap"
          onSubmit={() => {
            const filters = { ...draft, search: draft.search.trim() };
            setDraft(filters);
            if (filterKey(filters) !== filterKey(applied)) setApplied(filters);
          }}
        >
          <Labeled label="File or customer name" className="sm:flex-1 sm:min-w-32">
            <SearchInput
              value={draft.search}
              onChange={(search) => setDraft({ ...draft, search })}
              placeholder="Search names"
            />
          </Labeled>
          {/* Not a <label>: it would re-click the menu button on every choice. */}
          <div className="sm:w-40 xl:w-52">
            <span className="block text-[13px] font-medium text-slate-700 mb-1.5 dense:mb-1">Transaction type</span>
            <MultiSelect
              values={draft.transactionTypes}
              onChange={(v) => setDraft({ ...draft, transactionTypes: v })}
              options={types}
              placeholder="All types"
              className="[&>button]:h-11 dense:[&>button]:h-9 [&>button]:min-w-0"
            />
          </div>
          <DateRangePicker
            label="Date deleted"
            start={draft.startDate}
            end={draft.endDate}
            onChange={(startDate, endDate) => setDraft({ ...draft, startDate, endDate })}
            className="sm:w-60"
          />
          <div className="flex gap-2.5">
            <Button
              type="submit"
              disabled={!filtersChanged}
              className="h-11 dense:h-9 flex-1 px-5 disabled:bg-slate-100 disabled:text-slate-500 disabled:opacity-100 disabled:shadow-none"
            >
              Apply
            </Button>
            {(filtersApplied || filtersChanged) && (
              <Button
                type="button"
                variant="outline"
                className="h-11 dense:h-9"
                onClick={() => {
                  setDraft(EMPTY_FILTERS);
                  setApplied(EMPTY_FILTERS);
                }}
              >
                Clear
              </Button>
            )}
          </div>
        </FilterForm>
      </PageBand>

      <div className={`${PAGE_X} flex items-start gap-4`}>
        <div className="flex-1 min-w-0 bg-white border border-slate-200 rounded-2xl overflow-hidden">
          {error ? (
            <p role="alert" className="px-5 py-4 text-sm text-red-600">
              {error}
            </p>
          ) : (
            <div className="@container" aria-busy={loading}>
              <table
                className={`w-full table-fixed text-sm transition-opacity [&_td]:px-3 [&_th]:px-3 [&_tr>:first-child]:pl-5 [&_td]:align-top dense:[&_tbody_td]:py-2 dense:[&_tbody_th]:py-1 ${
                  loading && data ? "opacity-50" : ""
                }`}
              >
                <thead>
                  <tr className="text-left text-[13px] bg-slate-100 [&>th]:py-3.5 dense:[&>th]:py-2 [&>th]:font-semibold">
                    <th className="@min-[560px]:w-[50%] @min-[900px]:w-[34%]">Upload</th>
                    <th className={`${wide} w-[17%]`}>Branch</th>
                    <th className={medium}>Reason</th>
                    <th className={`${wide} w-50`}>Deleted</th>
                  </tr>
                </thead>
                <tbody>
                  {!data &&
                    Array.from({ length: 6 }).map((_, i) => (
                      <tr key={i} className="border-t border-slate-100">
                        <td className="py-3">
                          <Skeleton className="h-9" />
                        </td>
                        {otherColumns}
                      </tr>
                    ))}
                  {items.map((u, i) => {
                    const isOpen = u.doc_id === openId;
                    const day = manilaDateIso(u.deleted_at);
                    const newDay = i === 0 || manilaDateIso(items[i - 1].deleted_at) !== day;
                    return (
                      <Fragment key={u.doc_id}>
                        {newDay && (
                          <tr className="bg-slate-50 border-t border-slate-200">
                            <th scope="rowgroup" className="py-2 text-left text-[13px] font-semibold">
                              {dayLabel(day)}
                            </th>
                            {otherColumns}
                          </tr>
                        )}
                        <tr
                          onClick={() => setOpenId(u.doc_id)}
                          className={`border-t border-slate-100 cursor-pointer transition-colors ${
                            isOpen ? "bg-slate-100" : "hover:bg-slate-50"
                          }`}
                        >
                          <td className="py-3">
                            <button
                              type="button"
                              aria-label={`View details of ${u.filename}`}
                              aria-pressed={isOpen}
                              className="block w-full text-left"
                            >
                              <span className="block truncate font-medium" title={u.transaction_type}>
                                {u.transaction_type}
                              </span>
                              <span className="block truncate text-slate-600" title={u.filename}>
                                {u.filename}
                              </span>
                            </button>
                            {(u.customer_name || u.risk_level) && (
                              <span className="mt-1 flex items-center gap-2 text-[13px]" title={u.customer_name}>
                                <span className="truncate">{u.customer_name}</span>
                                {u.risk_level && (
                                  <span className="shrink-0">
                                    <RiskBadge level={u.risk_level} />
                                  </span>
                                )}
                              </span>
                            )}
                            <p className={`mt-1 line-clamp-2 break-words ${narrow}`}>
                              {u.deletion_reason || sourceLabel(u)}
                            </p>
                            <span className={`block mt-0.5 text-xs text-slate-500 ${notWide}`}>
                              {u.branch}, {formatManilaDateTime(u.deleted_at)}
                            </span>
                          </td>
                          <td className={`py-3 ${wide}`}>
                            <span className="block truncate" title={`${u.branch}, ${u.corporations}`}>
                              {u.branch}
                            </span>
                          </td>
                          <td className={`py-3 ${medium}`}>
                            {u.deletion_reason && (
                              <p className="line-clamp-2 break-words" title={u.deletion_reason}>
                                {u.deletion_reason}
                              </p>
                            )}
                            <span className={`block text-slate-500 ${u.deletion_reason ? "text-xs mt-0.5" : ""}`}>
                              {sourceLabel(u)}
                            </span>
                          </td>
                          <td className={`py-3 ${wide}`}>
                            <span className="block truncate" title={deletedBy(u)}>
                              {deletedBy(u)}
                            </span>
                            <span className="block text-xs text-slate-500">{formatManilaDateTime(u.deleted_at)}</span>
                          </td>
                        </tr>
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
              {data && items.length === 0 && (
                <EmptyState
                  icon={<TrashIcon className="w-5 h-5 text-slate-500" />}
                  title="No deleted records found"
                  description={filtersApplied ? "Try a different name, type or date." : undefined}
                />
              )}
              {data && (
                <div className="px-5 pb-3.5 dense:pb-2.5 empty:hidden [&>div]:mt-0 border-t border-slate-200 [&>div]:border-0">
                  <CursorPagination
                    page={pageNumber}
                    canPrev={canPrev}
                    hasMore={data.has_more}
                    loading={loading}
                    onPrev={prev}
                    onNext={() => next(data.next_cursor)}
                  />
                </div>
              )}
            </div>
          )}
        </div>

        {open && (
          <UploadViewer
            key={open.doc_id}
            noPhoto
            upload={{ ...open, image_url: "", timestamp: open.original_timestamp }}
            lead={
              <div className="px-5 py-4 dense:py-3 border-y border-slate-200">
                <p className="text-[13px] text-slate-500">Reason for deleting</p>
                <p className="text-sm font-medium break-words">{open.deletion_reason || "No reason was recorded"}</p>
              </div>
            }
            extraDetails={
              <>
                <Detail label="Deleted by">{deletedBy(open)}</Detail>
                <Detail label="Deleted">{formatManilaDateTime(open.deleted_at)}</Detail>
                <Detail label="How">{sourceLabel(open)}</Detail>
                {open.palawan_reference && <Detail label="Lotes">{open.palawan_reference}</Detail>}
              </>
            }
            onClose={() => setOpenId(null)}
            onPrev={openIndex > 0 ? () => setOpenId(items[openIndex - 1].doc_id) : undefined}
            onNext={openIndex < items.length - 1 ? () => setOpenId(items[openIndex + 1].doc_id) : undefined}
          />
        )}
      </div>
    </div>
  );
}

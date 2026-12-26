import { Fragment, useEffect, useState } from "react";
import {
  decideDeleteRequest,
  getVisibleTransactionTypes,
  listDeleteRequests,
  reviewDeleteRequest,
  type Brand,
  type DeleteRequest,
  type DeleteRequestsPage,
} from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useCursorPagination } from "../../lib/cursorPagination";
import { formatManilaDateTime, manilaDateIso } from "../../lib/date";
import { isKyc } from "../../lib/transactions";
import { ActionMenu, type ActionMenuItem } from "../ActionMenu";
import { FilterForm, Labeled, PAGE_X, PageBand, PageTop, SearchInput, dayLabel } from "../branch/pageParts";
import { Segmented } from "../branch/recordList";
import { Dialog } from "../Dialog";
import { ImageIcon, TrashIcon } from "../icons";
import { MultiSelect } from "../MultiSelect";
import { RiskBadge } from "../RiskBadge";
import { Badge, Button, CursorPagination, EmptyState, Field, Modal, Skeleton, inputClass } from "../ui";
import { Detail, UploadViewer } from "./UploadViewer";

type StatusFilter = DeleteRequest["status"] | "all";
// An admin forwards a pending request, a supervisor finalizes a reviewed one,
// and either of them can reject it at their own step.
type Decision = "forward" | "delete" | "reject";

const STATUS_TABS: { key: StatusFilter; text: string }[] = [
  { key: "pending", text: "Pending" },
  { key: "reviewed", text: "Reviewed" },
  { key: "approved", text: "Approved" },
  { key: "rejected", text: "Rejected" },
  { key: "all", text: "All" },
];

const DECISIONS: Record<Decision, { title: string; message: string; confirm: string; done: string }> = {
  forward: {
    title: "Forward to supervisor",
    message: "This marks the request as reviewed. A supervisor then makes the final decision.",
    confirm: "Mark reviewed",
    done: "was forwarded to the supervisor.",
  },
  delete: {
    title: "Approve and delete",
    message: "This permanently deletes the upload. It cannot be undone.",
    confirm: "Approve and delete",
    done: "was deleted.",
  },
  reject: {
    title: "Reject delete request",
    message: "The upload stays, and the branch will see that the request was rejected.",
    confirm: "Reject",
    done: "was kept. The request was rejected.",
  },
};

interface Filters {
  transactionTypes: string[];
  search: string;
}
const EMPTY_FILTERS: Filters = { transactionTypes: [], search: "" };
const filterKey = (f: Filters) => JSON.stringify([f.transactionTypes, f.search]);

function StatusBadge({ status }: { status: DeleteRequest["status"] }) {
  if (status === "pending") return <Badge tone="amber">Pending review</Badge>;
  if (status === "reviewed") return <Badge tone="blue">Awaiting supervisor</Badge>;
  if (status === "approved") return <Badge tone="red">Deleted</Badge>;
  return <Badge tone="slate">Rejected</Badge>;
}

export function DeleteRequests({ brand, onDecided }: { brand: Brand; onDecided: () => void }) {
  const { user } = useAuth();
  const canReview = user?.user_type === "admin" || user?.user_type === "super_admin";
  const canFinalize = user?.user_type === "supervisor" || user?.user_type === "super_admin";
  const isSupervisor = user?.user_type === "supervisor";

  const [status, setStatus] = useState<StatusFilter>(isSupervisor ? "reviewed" : "pending");
  const [types, setTypes] = useState<string[]>([]);
  // Filters only run on Apply: each run is a paid database query.
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(`${brand}|${status}|${filterKey(applied)}`);
  const [data, setData] = useState<DeleteRequestsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [deciding, setDeciding] = useState<{ request: DeleteRequest; decision: Decision } | null>(null);
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    let stale = false;
    getVisibleTransactionTypes(brand)
      .then((res) => !stale && setTypes(res.types))
      .catch(() => {});
    setDraft(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
    return () => {
      stale = true;
    };
  }, [brand]);

  // A different list: never keep the old rows on screen under the new tab.
  useEffect(() => {
    setData(null);
    setOpenId(null);
    setNotice(null);
  }, [brand, status, applied, cursor]);

  useEffect(() => {
    let stale = false;
    setError(null);
    setLoading(true);
    listDeleteRequests({
      brand,
      status,
      transaction_type: applied.transactionTypes.length ? applied.transactionTypes.join(",") : undefined,
      search: applied.search || undefined,
      cursor,
      page_size: 10,
    })
      .then((page) => {
        if (stale) return;
        // The last request on a later page was just decided.
        if (page.items.length === 0 && canPrev) prev();
        else setData(page);
      })
      .catch(() => {
        if (stale) return;
        setData(null);
        setError("Could not load delete requests");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand, status, applied, cursor, refresh]);

  const items = data?.items ?? [];
  const openIndex = items.findIndex((r) => r.request_id === openId);
  const open: DeleteRequest | undefined = items[openIndex];
  const filtersApplied = filterKey(applied) !== filterKey(EMPTY_FILTERS);
  const filtersChanged = filterKey(draft) !== filterKey(applied);

  function decisionsFor(r: DeleteRequest): Decision[] {
    if (r.status === "pending" && canReview) return ["forward", "reject"];
    if (r.status === "reviewed" && canFinalize) return ["delete", "reject"];
    return [];
  }

  function startDecision(request: DeleteRequest, decision: Decision) {
    setNote("");
    setDeciding({ request, decision });
  }

  async function confirmDecision() {
    if (!deciding) return;
    const { request, decision } = deciding;
    const send = request.status === "pending" ? reviewDeleteRequest : decideDeleteRequest;
    setSubmitting(true);
    try {
      await send(request.request_id, decision !== "reject", note.trim() || undefined);
      setNotice(`${request.filename} ${DECISIONS[decision].done}`);
      // Working through the list: move on to the next request.
      if (openId === request.request_id) {
        const i = items.findIndex((r) => r.request_id === request.request_id);
        setOpenId((items[i + 1] ?? items[i - 1])?.request_id ?? null);
      }
      onDecided();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setFailure(typeof detail === "string" ? detail : "Could not process this request.");
    } finally {
      setDeciding(null);
      setSubmitting(false);
      // Also after a failure: somebody else may have decided it already.
      setRefresh((n) => n + 1);
    }
  }

  const wide = "hidden @min-[900px]:table-cell";
  const notWide = "@min-[900px]:hidden";
  const medium = "hidden @min-[560px]:table-cell";
  const narrow = "@min-[560px]:hidden";
  // Fills out rows whose first cell spans the three columns that always show.
  // A wider colSpan would keep space for the hidden columns on narrow lists.
  const otherColumns = (
    <>
      <td className={medium} />
      <td className={wide} />
      <td className={wide} />
    </>
  );

  return (
    <div className="pb-8">
      {failure && <Dialog kind="error" title="Action Failed" message={failure} onClose={() => setFailure(null)} />}

      {deciding && (
        <Modal onClose={() => !submitting && setDeciding(null)}>
          <form
            className="p-6 space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              confirmDecision();
            }}
          >
            <div>
              <h2 className="text-base font-semibold text-slate-900">{DECISIONS[deciding.decision].title}</h2>
              <p className="mt-1 text-sm font-medium text-slate-900 break-words">{deciding.request.filename}</p>
              <p className="mt-1 text-sm text-slate-600">{DECISIONS[deciding.decision].message}</p>
            </div>
            <Field label="Note to branch (optional)">
              <textarea
                autoFocus
                aria-label="Note to branch (optional)"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                rows={2}
                maxLength={500}
                className={`${inputClass} resize-none`}
              />
            </Field>
            <div className="flex gap-2.5">
              <Button
                type="button"
                variant="outline"
                disabled={submitting}
                onClick={() => setDeciding(null)}
                className="flex-1 justify-center"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant={deciding.decision === "delete" ? "danger" : "primary"}
                loading={submitting}
                className="flex-1 justify-center"
              >
                {DECISIONS[deciding.decision].confirm}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      <PageBand>
        <PageTop
          title="Delete Requests"
          actions={
            <Segmented
              label="Status"
              value={status}
              onChange={setStatus}
              options={STATUS_TABS.filter((t) => !(isSupervisor && t.key === "pending"))}
            />
          }
        />

        <FilterForm
          activeCount={[applied.transactionTypes.length, applied.search].filter(Boolean).length}
          className="grid sm:flex"
          onSubmit={() => {
            const filters = { ...draft, search: draft.search.trim() };
            setDraft(filters);
            if (filterKey(filters) !== filterKey(applied)) setApplied(filters);
          }}
        >
          <Labeled label="File or customer name" className="sm:flex-1">
            <SearchInput
              value={draft.search}
              onChange={(search) => setDraft({ ...draft, search })}
              placeholder="Search names"
            />
          </Labeled>
          {/* Not a <label>: it would re-click the menu button on every choice. */}
          <div className="sm:w-52">
            <span className="block text-[13px] font-medium text-slate-700 mb-1.5 dense:mb-1">Transaction type</span>
            <MultiSelect
              values={draft.transactionTypes}
              onChange={(v) => setDraft({ ...draft, transactionTypes: v })}
              options={types}
              placeholder="All types"
              className="[&>button]:h-11 dense:[&>button]:h-9 [&>button]:min-w-0"
            />
          </div>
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
        <div className="flex-1 min-w-0">
          <p role="status" className="mb-3 text-sm text-slate-700 break-words empty:hidden">
            {notice}
          </p>
          <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
            {error ? (
              <p role="alert" className="px-5 py-4 text-sm text-red-600">
                {error}
              </p>
            ) : (
              <div className="@container" aria-busy={loading}>
                <table
                  className={`w-full table-fixed text-sm transition-opacity [&_td]:px-3 [&_th]:px-3 [&_td]:align-top dense:[&_tbody_td]:py-2 dense:[&_tbody_th]:py-1 ${
                    loading && data ? "opacity-50" : ""
                  }`}
                >
                  <thead>
                    <tr className="text-left text-[13px] bg-slate-100 [&>th]:py-3.5 dense:[&>th]:py-2 [&>th]:font-semibold">
                      <th className="w-17">
                        <span className="sr-only">Photo</span>
                      </th>
                      <th className="@min-[560px]:w-[42%] @min-[900px]:w-[30%]">Upload</th>
                      <th className={`${wide} w-[15%]`}>Branch</th>
                      <th className={medium}>Reason</th>
                      <th className={`${wide} w-46`}>Requested</th>
                      <th className="w-14">
                        <span className="sr-only">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {!data &&
                      Array.from({ length: 6 }).map((_, i) => (
                        <tr key={i} className="border-t border-slate-100">
                          <td colSpan={3} className="py-3 pl-5!">
                            <Skeleton className="h-9" />
                          </td>
                          {otherColumns}
                        </tr>
                      ))}
                    {items.map((r, i) => {
                      const isOpen = r.request_id === openId;
                      const day = manilaDateIso(r.requested_at);
                      const newDay = i === 0 || manilaDateIso(items[i - 1].requested_at) !== day;
                      const actions: ActionMenuItem[] = [
                        { label: "View photo", onClick: () => setOpenId(r.request_id) },
                        ...decisionsFor(r).map((d) => ({
                          label: DECISIONS[d].confirm,
                          onClick: () => startDecision(r, d),
                        })),
                      ];
                      return (
                        <Fragment key={r.request_id}>
                          {newDay && (
                            <tr className="bg-slate-50 border-t border-slate-200">
                              <th colSpan={3} scope="colgroup" className="py-2 pl-5! text-left text-[13px] font-semibold">
                                {dayLabel(day)}
                              </th>
                              {otherColumns}
                            </tr>
                          )}
                          <tr
                            onClick={() => setOpenId(r.request_id)}
                            className={`border-t border-slate-100 cursor-pointer transition-colors ${
                              isOpen ? "bg-slate-100" : "hover:bg-slate-50"
                            }`}
                          >
                            <td className="py-3 pl-5!">
                              <button
                                type="button"
                                aria-label={`View ${r.filename}`}
                                aria-pressed={isOpen}
                                className={`w-9 h-9 dense:w-8 dense:h-8 rounded-lg flex items-center justify-center transition-colors ${
                                  isOpen ? "bg-red-600 text-white" : "bg-slate-100 text-slate-500"
                                }`}
                              >
                                <ImageIcon className="w-[18px] h-[18px]" />
                              </button>
                            </td>
                            <td className="py-3">
                              <span className="block truncate font-medium" title={r.transaction_type}>
                                {r.transaction_type}
                              </span>
                              <span className="block truncate text-slate-600" title={r.filename}>
                                {r.filename}
                              </span>
                              {isKyc(r.transaction_type) && (r.customer_name || r.risk_level) && (
                                <span className="mt-1 flex items-center gap-2 text-[13px]" title={r.customer_name}>
                                  <span className="truncate">{r.customer_name}</span>
                                  {r.risk_level && (
                                    <span className="shrink-0">
                                      <RiskBadge level={r.risk_level} />
                                    </span>
                                  )}
                                </span>
                              )}
                              <p className={`mt-1 line-clamp-2 break-words ${narrow}`}>{r.reason}</p>
                              <span className={`block mt-0.5 text-xs text-slate-500 ${notWide}`}>
                                {r.branch}, {formatManilaDateTime(r.requested_at)}
                              </span>
                              {status === "all" && (
                                <span className="block mt-1.5">
                                  <StatusBadge status={r.status} />
                                </span>
                              )}
                            </td>
                            <td className={`py-3 ${wide}`}>
                              <span className="block truncate" title={`${r.branch}, ${r.corporations}`}>
                                {r.branch}
                              </span>
                            </td>
                            <td className={`py-3 ${medium}`}>
                              <p className="line-clamp-2 break-words" title={r.reason}>
                                {r.reason}
                              </p>
                            </td>
                            <td className={`py-3 ${wide}`}>
                              <span className="block truncate" title={r.requested_by}>
                                {r.requested_by}
                              </span>
                              <span className="block text-xs text-slate-500">{formatManilaDateTime(r.requested_at)}</span>
                            </td>
                            <td className="py-2 text-right" onClick={(e) => e.stopPropagation()}>
                              <ActionMenu items={actions} />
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
                    title="No delete requests found"
                    description={filtersApplied ? "Try a different name or type." : undefined}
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
        </div>

        {open && (
          <UploadViewer
            key={open.request_id}
            upload={{
              doc_id: open.upload_doc_id,
              transaction_type: open.transaction_type,
              filename: open.filename,
              // An approved request's photo no longer exists.
              image_url: open.status === "approved" ? "" : open.image_url,
              date: open.upload_date,
              uploaded_by: open.uploaded_by,
              branch: open.branch,
              corporations: open.corporations,
              customer_name: open.customer_name,
              risk_level: open.risk_level,
              compliance_tags: open.compliance_tags,
            }}
            missingPhoto={open.status === "approved" ? "This photo was deleted." : undefined}
            lead={
              <div className="px-5 py-4 dense:py-3 border-b border-slate-200 space-y-3">
                <div>
                  <p className="text-[13px] text-slate-500">Reason for deleting</p>
                  <p className="max-h-20 overflow-y-auto text-sm font-medium break-words">{open.reason}</p>
                </div>
                {decisionsFor(open).length > 0 ? (
                  <div className="flex gap-2.5">
                    {decisionsFor(open).map((d) => (
                      <Button
                        key={d}
                        variant={d === "delete" ? "danger" : d === "forward" ? "primary" : "outline"}
                        disabled={loading}
                        onClick={() => startDecision(open, d)}
                        className={`h-11 dense:h-9 ${d === "reject" ? "px-6" : "flex-1"}`}
                      >
                        {DECISIONS[d].confirm}
                      </Button>
                    ))}
                  </div>
                ) : (
                  <div className="flex flex-wrap items-center gap-2 text-[13px] text-slate-600">
                    <StatusBadge status={open.status} />
                    {open.status === "pending" && "An admin needs to review this first."}
                    {open.status === "reviewed" && "A supervisor makes the final decision."}
                  </div>
                )}
              </div>
            }
            extraDetails={
              <>
                {open.review_note && <Detail label="Admin note">{open.review_note}</Detail>}
                {open.decision_note && open.decision_note !== open.review_note && (
                  <Detail label="Supervisor note">{open.decision_note}</Detail>
                )}
                <Detail label="Requested by">{open.requested_by}</Detail>
                <Detail label="Requested">{formatManilaDateTime(open.requested_at)}</Detail>
                {open.reviewed_by && <Detail label="Reviewed by">{open.reviewed_by}</Detail>}
              </>
            }
            keysDisabled={!!deciding || !!failure}
            onClose={() => setOpenId(null)}
            onPrev={openIndex > 0 ? () => setOpenId(items[openIndex - 1].request_id) : undefined}
            onNext={openIndex < items.length - 1 ? () => setOpenId(items[openIndex + 1].request_id) : undefined}
          />
        )}
      </div>
    </div>
  );
}

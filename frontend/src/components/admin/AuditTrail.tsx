import { Fragment, useEffect, useState } from "react";
import { AUDIT_ACTIONS, formatAuditDetails, formatAuditValue, getAuditLog, type AuditPage, type Brand } from "../../lib/api";
import { useCursorPagination } from "../../lib/cursorPagination";
import { formatManilaDateTime, manilaDateIso } from "../../lib/date";
import { FilterForm, Labeled, PAGE_X, PageBand, PageTop, SearchInput, controlClass } from "../branch/pageParts";
import { DayRow, FilterButtons, ListError, ListFooter, ListPanel, RecordTable, medium, narrow, notWide, wide } from "../branch/recordList";
import { AuditIcon } from "../icons";
import { CursorPagination, EmptyState } from "../ui";

interface Filters {
  action: string;
  actor: string;
}
const EMPTY_FILTERS: Filters = { action: "", actor: "" };
const filterKey = (f: Filters) => JSON.stringify([f.action, f.actor]);

const ACTION_LABELS = new Map(AUDIT_ACTIONS.map((a) => [a.value, a.label]));
// "upload_date" reads as "Upload date".
function words(key: string): string {
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function AuditTrail({ brand }: { brand: Brand }) {
  // Filters only run on Apply: each run is a paid database query.
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(`${brand}|${filterKey(applied)}`);
  const [data, setData] = useState<AuditPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    let stale = false;
    setOpenId(null);
    setError(null);
    setLoading(true);
    getAuditLog({
      brand,
      action: applied.action || undefined,
      actor: applied.actor || undefined,
      cursor,
      page_size: 20,
    })
      .then((page) => !stale && setData(page))
      .catch(() => {
        if (stale) return;
        setData(null);
        setError("Could not load audit trail");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [brand, applied, cursor]);

  const items = data?.items ?? [];
  const filtersApplied = filterKey(applied) !== filterKey(EMPTY_FILTERS);

  return (
    <div className="pb-8">
      <PageBand>
        <PageTop title="Audit Trail" />
        <FilterForm
          activeCount={Object.values(applied).filter(Boolean).length}
          className="grid sm:flex"
          onSubmit={() => {
            const filters = { ...draft, actor: draft.actor.trim() };
            setDraft(filters);
            if (filterKey(filters) !== filterKey(applied)) setApplied(filters);
          }}
        >
          <Labeled label="Username" className="sm:flex-1">
            <SearchInput
              value={draft.actor}
              onChange={(actor) => setDraft({ ...draft, actor })}
              placeholder="Search usernames"
            />
          </Labeled>
          <Labeled label="Event" className="sm:w-64">
            <select
              value={draft.action}
              onChange={(e) => setDraft({ ...draft, action: e.target.value })}
              className={controlClass}
            >
              <option value="">All events</option>
              {AUDIT_ACTIONS.map((a) => (
                <option key={a.value} value={a.value}>
                  {a.label}
                </option>
              ))}
            </select>
          </Labeled>
          <FilterButtons
            changed={filterKey(draft) !== filterKey(applied)}
            applied={filtersApplied}
            onClear={() => {
              setDraft(EMPTY_FILTERS);
              setApplied(EMPTY_FILTERS);
            }}
          />
        </FilterForm>
      </PageBand>

      <div className={PAGE_X}>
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
                    <th className="@min-[560px]:w-[38%] @min-[900px]:w-[22%]">Event</th>
                    <th className={`${wide} w-[20%]`}>Done by</th>
                    <th className={medium}>Details</th>
                    <th className={`${wide} w-48`}>Time</th>
                  </>
                }
              >
                {items.map((e, i) => {
                  const isOpen = e.doc_id === openId;
                  const day = manilaDateIso(e.timestamp);
                  const who = e.actor_display_name ?? e.actor;
                  const entries = Object.entries(e.details ?? {});
                  // One line until the row is clicked, then every value.
                  const details = isOpen ? (
                    <dl className="space-y-1">
                      {entries.map(([key, value]) => (
                        <div key={key} className="grid @min-[420px]:grid-cols-[9rem_1fr] @min-[420px]:gap-3">
                          <dt className="text-slate-500">{words(key)}</dt>
                          <dd className="min-w-0 break-words">{formatAuditValue(value)}</dd>
                        </div>
                      ))}
                    </dl>
                  ) : (
                    <p className="line-clamp-2 break-words text-slate-600">{formatAuditDetails(e.details)}</p>
                  );
                  return (
                    <Fragment key={e.doc_id}>
                      {(i === 0 || manilaDateIso(items[i - 1].timestamp) !== day) && (
                        <DayRow
                          day={day}
                          rest={
                            <>
                              <td className={wide} />
                              <td className={medium} />
                              <td className={wide} />
                            </>
                          }
                        />
                      )}
                      <tr
                        onClick={() => {
                          // Selecting text to copy it is not a click.
                          if (!window.getSelection()?.toString()) setOpenId(isOpen ? null : e.doc_id);
                        }}
                        className={`border-t border-slate-100 cursor-pointer transition-colors ${
                          isOpen ? "bg-slate-50" : "hover:bg-slate-50"
                        }`}
                      >
                        <td>
                          <button type="button" aria-expanded={isOpen} className="block w-full text-left font-medium break-words">
                            {ACTION_LABELS.get(e.action) ?? words(e.action)}
                          </button>
                          <span className={`block mt-0.5 text-xs text-slate-500 break-words ${notWide}`}>
                            {who}, {formatManilaDateTime(e.timestamp)}
                          </span>
                          <div className={`mt-1 text-[13px] ${narrow}`}>{details}</div>
                        </td>
                        <td className={wide}>
                          <span className="block break-words">{who}</span>
                          {e.actor_display_name && (
                            <span className="block text-xs text-slate-500 break-words">{e.actor}</span>
                          )}
                        </td>
                        <td className={`text-[13px] ${medium}`}>{details}</td>
                        <td className={`text-slate-600 ${wide}`}>{formatManilaDateTime(e.timestamp)}</td>
                      </tr>
                    </Fragment>
                  );
                })}
              </RecordTable>
              {data && items.length === 0 && (
                <EmptyState
                  icon={<AuditIcon className="w-5 h-5 text-slate-500" />}
                  title="No audit entries found"
                  description={filtersApplied ? "Try a different username or event." : undefined}
                />
              )}
              {data && (
                <ListFooter>
                  <CursorPagination
                    page={pageNumber}
                    canPrev={canPrev}
                    hasMore={data.has_more}
                    loading={loading}
                    onPrev={prev}
                    onNext={() => next(data.next_cursor)}
                    summary={data.total_count != null ? `${data.total_count} events` : undefined}
                  />
                </ListFooter>
              )}
            </>
          )}
        </ListPanel>
      </div>
    </div>
  );
}

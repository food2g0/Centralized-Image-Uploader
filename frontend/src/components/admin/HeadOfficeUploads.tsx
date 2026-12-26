import { Fragment, useEffect, useState } from "react";
import {
  listHeadOfficeDepartmentConfig,
  listHeadOfficeDepartments,
  listHeadOfficeUploads,
  type Brand,
  type HeadOfficeDepartmentConfig,
  type HeadOfficeUpload,
  type HeadOfficeUploadsPage,
} from "../../lib/api";
import { useCursorPagination } from "../../lib/cursorPagination";
import { formatManilaDateTime, manilaDateIso } from "../../lib/date";
import { formatFileSize, isImageName } from "../../lib/files";
import { FilterForm, Labeled, PAGE_X, PageBand, PageTop, SearchInput, controlClass } from "../branch/pageParts";
import { DayRow, FilterButtons, ListError, ListFooter, ListPanel, RecordTable, medium, notWide, wide } from "../branch/recordList";
import { BuildingIcon } from "../icons";
import { Button, CursorPagination, EmptyState } from "../ui";
import { Detail, UploadViewer } from "../uploads/UploadViewer";

interface Filters {
  department: string;
  transactionType: string;
  search: string;
}
const EMPTY_FILTERS: Filters = { department: "", transactionType: "", search: "" };
const filterKey = (f: Filters) => JSON.stringify([f.department, f.transactionType, f.search]);

// Documents filed by Head Office departments.
export function HeadOfficeUploads({ brand }: { brand: Brand }) {
  const [departments, setDepartments] = useState<string[]>([]);
  const [config, setConfig] = useState<HeadOfficeDepartmentConfig>({});
  // Filters only run on Apply: each run is a paid database query.
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(`${brand}|${filterKey(applied)}`);
  const [data, setData] = useState<HeadOfficeUploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    listHeadOfficeDepartments().then(setDepartments).catch(() => {});
    listHeadOfficeDepartmentConfig().then(setConfig).catch(() => {});
  }, []);

  useEffect(() => {
    // A slow answer for the previous choice must not replace the current one.
    let stale = false;
    setOpenId(null);
    setError(null);
    setLoading(true);
    listHeadOfficeUploads({
      department: applied.department || undefined,
      transaction_type: applied.transactionType || undefined,
      brand,
      search: applied.search || undefined,
      cursor,
      page_size: 10,
    })
      .then((page) => !stale && setData(page))
      .catch(() => {
        if (stale) return;
        setData(null);
        setError("Could not load Head Office uploads");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [brand, applied, cursor]);

  const types = draft.department
    ? config[draft.department]?.transactions ?? []
    : Array.from(new Set(Object.values(config).flatMap((c) => c.transactions))).sort();
  const items = data?.items ?? [];
  const openIndex = items.findIndex((u) => u.doc_id === openId);
  const open: HeadOfficeUpload | undefined = items[openIndex];
  const openIsImage = !!open && isImageName(open.filename);
  const filtersApplied = filterKey(applied) !== filterKey(EMPTY_FILTERS);

  return (
    <div className="pb-8">
      <PageBand>
        <PageTop title="Head Office" />
        <FilterForm
          activeCount={Object.values(applied).filter(Boolean).length}
          className="grid sm:flex sm:flex-wrap"
          onSubmit={() => {
            const filters = { ...draft, search: draft.search.trim() };
            setDraft(filters);
            if (filterKey(filters) !== filterKey(applied)) setApplied(filters);
          }}
        >
          <Labeled label="File, corporation or uploader" className="sm:flex-1 sm:min-w-32">
            <SearchInput
              value={draft.search}
              onChange={(search) => setDraft({ ...draft, search })}
              placeholder="Search names"
            />
          </Labeled>
          <Labeled label="Department" className="sm:w-52">
            <select
              value={draft.department}
              // The document types depend on the department.
              onChange={(e) => setDraft({ ...draft, department: e.target.value, transactionType: "" })}
              className={controlClass}
            >
              <option value="">All departments</option>
              {departments.map((d) => (
                <option key={d}>{d}</option>
              ))}
            </select>
          </Labeled>
          <Labeled label="Document type" className="sm:w-52">
            <select
              value={draft.transactionType}
              onChange={(e) => setDraft({ ...draft, transactionType: e.target.value })}
              className={controlClass}
            >
              <option value="">All types</option>
              {types.map((t) => (
                <option key={t}>{t}</option>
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

      <div className={`${PAGE_X} flex items-start gap-4`}>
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
                    <th className="@min-[560px]:w-[55%] @min-[900px]:w-[36%]">Document</th>
                    <th className={medium}>Department</th>
                    <th className={wide}>Corporation</th>
                    <th className={`${wide} w-50`}>Uploaded</th>
                  </>
                }
              >
                {items.map((u, i) => {
                  const isOpen = u.doc_id === openId;
                  const day = manilaDateIso(u.timestamp);
                  return (
                    <Fragment key={u.doc_id}>
                      {(i === 0 || manilaDateIso(items[i - 1].timestamp) !== day) && (
                        <DayRow
                          day={day}
                          rest={
                            <>
                              <td className={medium} />
                              <td className={wide} />
                              <td className={wide} />
                            </>
                          }
                        />
                      )}
                      <tr
                        onClick={() => setOpenId(u.doc_id)}
                        className={`border-t border-slate-100 cursor-pointer transition-colors ${
                          isOpen ? "bg-slate-100" : "hover:bg-slate-50"
                        }`}
                      >
                        <td>
                          <button
                            type="button"
                            aria-label={`View ${u.filename}`}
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
                          <span className={`block mt-0.5 text-xs text-slate-500 break-words ${notWide}`}>
                            {u.corporation}
                          </span>
                          <span className={`block mt-0.5 text-xs text-slate-500 break-words ${notWide}`}>
                            {u.uploaded_by}, {formatManilaDateTime(u.timestamp)}
                          </span>
                        </td>
                        <td className={medium}>
                          <span className="block break-words">{u.department}</span>
                        </td>
                        <td className={wide}>
                          <span className="block break-words">{u.corporation}</span>
                        </td>
                        <td className={wide}>
                          <span className="block truncate" title={u.uploaded_by}>
                            {u.uploaded_by}
                          </span>
                          <span className="block text-xs text-slate-500">{formatManilaDateTime(u.timestamp)}</span>
                        </td>
                      </tr>
                    </Fragment>
                  );
                })}
              </RecordTable>
              {data && items.length === 0 && (
                <EmptyState
                  icon={<BuildingIcon className="w-5 h-5 text-slate-500" />}
                  title="No Head Office uploads found"
                  description={filtersApplied ? "Try a different name, department or type." : undefined}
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
                  />
                </ListFooter>
              )}
            </>
          )}
        </ListPanel>

        {open && (
          <UploadViewer
            key={open.doc_id}
            noPhoto={!openIsImage}
            upload={{
              doc_id: open.doc_id,
              transaction_type: open.transaction_type,
              filename: open.filename,
              image_url: open.file_url,
              uploaded_by: open.uploaded_by,
              corporations: open.corporation,
              timestamp: open.timestamp,
            }}
            lead={
              openIsImage ? undefined : (
                <div className="px-5 py-4 dense:py-3 border-y border-slate-200">
                  <Button
                    onClick={() => window.open(open.file_url, "_blank", "noreferrer")}
                    disabled={!open.file_url}
                    className="w-full h-11 dense:h-9"
                  >
                    Open document
                  </Button>
                </div>
              )
            }
            extraDetails={
              <>
                <Detail label="Department">{open.department}</Detail>
                {open.file_size > 0 && <Detail label="File size">{formatFileSize(open.file_size)}</Detail>}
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

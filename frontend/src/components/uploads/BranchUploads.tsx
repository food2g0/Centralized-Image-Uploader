import { useEffect, useState } from "react";
import {
  downloadUploadsZip,
  getVisibleTransactionTypes,
  listUnregisteredBranches,
  listUploads,
  listVisibleBranches,
  updateUpload,
  type Brand,
  type UploadRecord,
  type UploadsPage,
} from "../../lib/api";
import { useCursorPagination } from "../../lib/cursorPagination";
import { useUploadsView } from "../../lib/useUploadsView";
import { FilterForm, Labeled, PAGE_X, PageBand, PageTop, SearchInput } from "../branch/pageParts";
import { DateRangePicker } from "../DateRangePicker";
import { DailyReportCard } from "../DailyReportCard";
import { ConfirmDialog, Dialog } from "../Dialog";
import { DocumentsIcon } from "../icons";
import { MultiSelect } from "../MultiSelect";
import { ReconciliationBanner } from "../ReconciliationBanner";
import { SearchableSelect } from "../SearchableSelect";
import { Spinner } from "../Spinner";
import { Button, EmptyState } from "../ui";
import { SelectionBar, UploadsTable } from "./UploadsTable";
import { UploadViewer, type UploadEdit } from "./UploadViewer";
import { ViewToggle } from "./ViewToggle";

interface Filters {
  transactionTypes: string[];
  search: string;
  startDate: string;
  endDate: string;
}
const EMPTY_FILTERS: Filters = { transactionTypes: [], search: "", startDate: "", endDate: "" };

const filterKey = (f: Filters) => JSON.stringify([f.transactionTypes, f.search, f.startDate, f.endDate]);

export function BranchUploads({ brand }: { brand: Brand }) {
  const [view, setView] = useUploadsView();
  const [branches, setBranches] = useState<string[]>([]);
  const [branch, setBranch] = useState("");
  const [branchesLoading, setBranchesLoading] = useState(true);
  const [unregisteredBranches, setUnregisteredBranches] = useState<Set<string>>(new Set());
  const [types, setTypes] = useState<string[]>([]);
  // Filters only run on Apply: each run is a paid database query.
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(`${branch}|${brand}|${filterKey(applied)}`);
  const [data, setData] = useState<UploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [downloadingZip, setDownloadingZip] = useState(false);
  const [downloadProgress, setDownloadProgress] = useState<number | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [edit, setEdit] = useState<UploadEdit | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);
  // What the user was about to do when unsaved edits got in the way.
  const [afterDiscard, setAfterDiscard] = useState<(() => void) | null>(null);

  // Brand changed: reload this admin's visible branch list and reset filters.
  useEffect(() => {
    let stale = false;
    setBranchesLoading(true);
    listVisibleBranches(brand)
      .then((list) => {
        if (stale) return;
        setBranches(list);
        setBranch((current) => (list.includes(current) ? current : list[0] ?? ""));
      })
      .catch(() => !stale && setError("Could not load branches"))
      .finally(() => !stale && setBranchesLoading(false));
    listUnregisteredBranches(brand)
      .then((list) => !stale && setUnregisteredBranches(new Set(list)))
      .catch(() => {});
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
    setSelected(new Set());
    setOpenId(null);
    setEdit(null);
  }, [branch, brand, applied, cursor]);

  useEffect(() => {
    if (!branch) {
      setData(null);
      return;
    }
    // A slow answer for the previous branch must not replace the current one.
    let stale = false;
    setError(null);
    setLoading(true);
    listUploads({
      branch,
      transaction_type: applied.transactionTypes.length ? applied.transactionTypes.join(",") : undefined,
      start_date: applied.startDate || undefined,
      end_date: applied.endDate || undefined,
      search: applied.search || undefined,
      brand,
      cursor,
      page_size: 10,
    })
      .then((page) => !stale && setData(page))
      .catch(() => {
        if (stale) return;
        // Never leave another branch's records under this branch's name.
        setData(null);
        setError("Could not load uploads");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [branch, brand, applied, cursor, refresh]);

  const items = data?.items ?? [];
  const openIndex = items.findIndex((u) => u.doc_id === openId);
  const open: UploadRecord | undefined = items[openIndex];
  const dirty = !!open && !!edit && (edit.filename.trim() !== open.filename || edit.date !== open.date);
  const filtersApplied = filterKey(applied) !== filterKey(EMPTY_FILTERS);
  const filtersChanged = filterKey(draft) !== filterKey(applied);

  function leaveEdit(action: () => void) {
    if (savingEdit) return;
    const run = () => {
      setEdit(null);
      action();
    };
    if (dirty) setAfterDiscard(() => run);
    else run();
  }

  const openRecord = (u: UploadRecord) => {
    if (u.doc_id !== openId) leaveEdit(() => setOpenId(u.doc_id));
  };

  function startEdit(u: UploadRecord) {
    if (u.doc_id === openId && edit) return;
    leaveEdit(() => {
      setOpenId(u.doc_id);
      setEdit({ filename: u.filename, date: u.date });
    });
  }

  async function saveEdit() {
    const filename = edit?.filename.trim();
    if (!open || !edit || !filename || !edit.date) return;
    setSavingEdit(true);
    try {
      await updateUpload(open.doc_id, { filename, date: edit.date });
      setEdit(null);
      setRefresh((n) => n + 1);
      setDialog({ kind: "success", title: "Updated", message: "Upload's filename and transaction date were saved." });
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update this upload." });
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleDownloadSelected() {
    setDownloadingZip(true);
    try {
      await downloadUploadsZip(Array.from(selected), setDownloadProgress);
    } catch {
      setDialog({ kind: "error", title: "Download Failed", message: "Could not download the selected upload(s)." });
    } finally {
      setDownloadingZip(false);
      setDownloadProgress(null);
    }
  }

  return (
    <div className="pb-8">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {afterDiscard && (
        <ConfirmDialog
          title="Discard Changes"
          message="You've made changes to the filename or transaction date that haven't been saved. Discard them?"
          confirmLabel="Discard"
          onConfirm={() => {
            afterDiscard();
            setAfterDiscard(null);
          }}
          onCancel={() => setAfterDiscard(null)}
        />
      )}

      <PageBand>
        <PageTop
          title="Branch Uploads"
          actions={
            <div className="flex flex-wrap gap-2.5 w-full sm:w-auto">
              {branchesLoading ? (
                <div className="flex items-center gap-2 h-11 dense:h-9 text-slate-500 text-sm">
                  <Spinner size={16} />
                  Loading branches...
                </div>
              ) : (
                <SearchableSelect
                  value={branch}
                  onChange={(b) => leaveEdit(() => setBranch(b))}
                  options={branches}
                  placeholder="Select branch"
                  tagged={unregisteredBranches}
                  className="w-full sm:w-64 [&>button]:h-11 dense:[&>button]:h-9 [&>button]:font-medium"
                />
              )}
              <DailyReportCard branch={branch} brand={brand} compact />
              <ViewToggle view={view} onChange={setView} />
            </div>
          }
        />

        <FilterForm
          activeCount={[applied.transactionTypes.length, applied.search, applied.startDate, applied.endDate].filter(Boolean).length}
          className="grid grid-cols-2 sm:flex sm:flex-wrap"
          onSubmit={() => {
            const filters = { ...draft, search: draft.search.trim() };
            setDraft(filters);
            if (filterKey(filters) !== filterKey(applied)) leaveEdit(() => setApplied(filters));
          }}
        >
          <Labeled label="File name" className="col-span-2 sm:flex-1 sm:min-w-32">
            <SearchInput
              value={draft.search}
              onChange={(search) => setDraft({ ...draft, search })}
              placeholder="Search file names"
            />
          </Labeled>
          {/* Not a <label>: it would re-click the menu button on every choice. */}
          <div className="col-span-2 sm:w-40 xl:w-52">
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
            label="Transaction date"
            start={draft.startDate}
            end={draft.endDate}
            onChange={(startDate, endDate) => setDraft({ ...draft, startDate, endDate })}
            className="col-span-2 sm:w-60"
          />
          <div className="col-span-2 flex gap-2.5">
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
                onClick={() =>
                  leaveEdit(() => {
                    setDraft(EMPTY_FILTERS);
                    if (filtersApplied) setApplied(EMPTY_FILTERS);
                  })
                }
              >
                Clear
              </Button>
            )}
          </div>
        </FilterForm>
      </PageBand>

      <div className={`${PAGE_X} mb-4 dense:mb-3 empty:hidden`}>
        <ReconciliationBanner branch={branch} brand={brand} wide />
      </div>

      <div className={`${PAGE_X} flex items-start gap-4`}>
        <div className="flex-1 min-w-0">
          <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
            {error && (
              <p role="alert" className="px-5 py-4 text-sm text-red-600">
                {error}
              </p>
            )}
            {!branch && !error && !branchesLoading && (
              <EmptyState
                icon={<DocumentsIcon className="w-5 h-5 text-slate-500" />}
                title={`No ${brand} branches in your group`}
              />
            )}
            {(branch || branchesLoading) && !error && (
              <UploadsTable
                view={view}
                data={data}
                loading={loading}
                openId={openId}
                onOpen={openRecord}
                selected={selected}
                onSelect={setSelected}
                actions={(u) => [
                  { label: "View photo", onClick: () => openRecord(u) },
                  { label: "Edit details", onClick: () => startEdit(u) },
                ]}
                emptyHint={filtersApplied ? "Try a different file name, type or date." : undefined}
                page={pageNumber}
                canPrev={canPrev}
                onPrev={() => leaveEdit(prev)}
                onNext={() => leaveEdit(() => next(data?.next_cursor))}
              />
            )}
          </div>

          <SelectionBar
            count={selected.size}
            downloading={downloadingZip}
            progress={downloadProgress}
            onClear={() => setSelected(new Set())}
            onDownload={handleDownloadSelected}
          />
        </div>

        {open && (
          <UploadViewer
            key={open.doc_id}
            upload={open}
            editing={{
              edit,
              saving: savingEdit,
              onChange: setEdit,
              onStart: () => startEdit(open),
              onCancel: () => leaveEdit(() => {}),
              onSave: saveEdit,
            }}
            keysDisabled={!!dialog || !!afterDiscard}
            onClose={() => leaveEdit(() => setOpenId(null))}
            onPrev={openIndex > 0 ? () => openRecord(items[openIndex - 1]) : undefined}
            onNext={openIndex < items.length - 1 ? () => openRecord(items[openIndex + 1]) : undefined}
          />
        )}
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import {
  RISK_LEVEL_OPTIONS,
  downloadUploadsZip,
  getVisibleTransactionTypes,
  listUploads,
  listUploadsCorporations,
  listVisibleBranches,
  updateComplianceTags,
  type Brand,
  type ComplianceTag,
  type RiskLevel,
  type UploadRecord,
  type UploadsPage,
} from "../../lib/api";
import { useCursorPagination } from "../../lib/cursorPagination";
import { useUploadsView } from "../../lib/useUploadsView";
import { FilterForm, Labeled, PAGE_X, PageBand, PageTop, SearchInput, controlClass } from "../branch/pageParts";
import { DateRangePicker } from "../DateRangePicker";
import { Dialog } from "../Dialog";
import { MultiSelect } from "../MultiSelect";
import { SearchableSelect } from "../SearchableSelect";
import { Button } from "../ui";
import { SelectionBar, UploadsTable } from "./UploadsTable";
import { UploadViewer } from "./UploadViewer";
import { ViewToggle } from "./ViewToggle";

const GROUPS = [
  { key: "group1", label: "Group 1" },
  { key: "group2", label: "Group 2" },
  { key: "group3", label: "Group 3" },
  { key: "global_reliance", label: "Global Reliance" },
];
const ALL_BRANCHES = "All branches";

interface Filters {
  branch: string;
  corporation: string;
  transactionTypes: string[];
  search: string;
  startDate: string;
  endDate: string;
  risk: RiskLevel | "";
}
const EMPTY_FILTERS: Filters = {
  branch: "",
  corporation: "",
  transactionTypes: [],
  search: "",
  startDate: "",
  endDate: "",
  risk: "",
};

const filterKey = (f: Filters) =>
  JSON.stringify([f.branch, f.corporation, f.transactionTypes, f.search, f.startDate, f.endDate, f.risk]);

// Branch uploads across a whole group, for the Liaison-Compliance department.
// Records can't be edited here; only compliance tags on KYC records can.
export function ComplianceUploads({ brand }: { brand: Brand }) {
  const [view, setView] = useUploadsView();
  const [group, setGroup] = useState("group1");
  const [branches, setBranches] = useState<string[]>([]);
  const [branchesLoading, setBranchesLoading] = useState(true);
  const [corporations, setCorporations] = useState<string[]>([]);
  const [types, setTypes] = useState<string[]>([]);
  // Filters only run on Search: each run is a paid database query.
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(`${brand}|${group}|${filterKey(applied)}`);
  const [data, setData] = useState<UploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [downloadingZip, setDownloadingZip] = useState(false);
  const [downloadProgress, setDownloadProgress] = useState<number | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [savingTags, setSavingTags] = useState(false);
  const [dialog, setDialog] = useState<{ title: string; message: string } | null>(null);

  // Branches, corporations and types all depend on the group.
  useEffect(() => {
    let stale = false;
    setBranchesLoading(true);
    listVisibleBranches(brand, group)
      .then((list) => !stale && setBranches(list))
      .catch(() => !stale && setBranches([]))
      .finally(() => !stale && setBranchesLoading(false));
    getVisibleTransactionTypes(brand, group)
      .then((res) => !stale && setTypes(res.types))
      .catch(() => !stale && setTypes([]));
    setDraft(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
    return () => {
      stale = true;
    };
  }, [brand, group]);

  useEffect(() => {
    let stale = false;
    listUploadsCorporations(group)
      .then((list) => !stale && setCorporations(list))
      .catch(() => !stale && setCorporations([]));
    return () => {
      stale = true;
    };
  }, [group]);

  useEffect(() => {
    // A slow answer for the previous group must not replace the current one.
    let stale = false;
    setSelected(new Set());
    setOpenId(null);
    setError(null);
    setLoading(true);
    listUploads({
      // Picking a corporation broadens the view to every branch under it,
      // overriding the branch selection rather than combining with it.
      // Neither one selected is a valid "All branches, all corporations"
      // query on its own - handled server-side for this group.
      branch: applied.corporation ? undefined : applied.branch || undefined,
      brand,
      group,
      transaction_type: applied.transactionTypes.length ? applied.transactionTypes.join(",") : undefined,
      search: applied.search || undefined,
      corporation: applied.corporation || undefined,
      start_date: applied.startDate || undefined,
      end_date: applied.endDate || undefined,
      risk_level: applied.risk || undefined,
      cursor,
      page_size: 10,
    })
      .then((page) => !stale && setData(page))
      .catch(() => {
        if (stale) return;
        setData(null);
        setError("Could not load uploads");
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [brand, group, applied, cursor]);

  const items = data?.items ?? [];
  const openIndex = items.findIndex((u) => u.doc_id === openId);
  const open: UploadRecord | undefined = items[openIndex];
  const filtersApplied = filterKey(applied) !== filterKey(EMPTY_FILTERS);
  const filtersChanged = filterKey(draft) !== filterKey(applied);

  async function toggleTag(u: UploadRecord, tag: ComplianceTag) {
    const current = u.compliance_tags ?? [];
    const tags = current.includes(tag) ? current.filter((t) => t !== tag) : [...current, tag];
    setSavingTags(true);
    try {
      await updateComplianceTags(u.doc_id, tags);
      setData(
        (page) =>
          page && {
            ...page,
            items: page.items.map((it) => (it.doc_id === u.doc_id ? { ...it, compliance_tags: tags } : it)),
          }
      );
    } catch {
      setDialog({ title: "Tag Not Saved", message: "Could not update the compliance tags. Please try again." });
    } finally {
      setSavingTags(false);
    }
  }

  async function handleDownloadSelected() {
    setDownloadingZip(true);
    try {
      await downloadUploadsZip(Array.from(selected), setDownloadProgress);
    } catch {
      setDialog({ title: "Download Failed", message: "Could not download the selected upload(s)." });
    } finally {
      setDownloadingZip(false);
      setDownloadProgress(null);
    }
  }

  return (
    <div className="pb-8">
      {dialog && (
        <Dialog kind="error" title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}

      <PageBand>
        <PageTop
          title="Branch Uploads"
          actions={
            <div className="flex gap-2.5 w-full sm:w-auto">
              <select
                aria-label="Group"
                value={group}
                onChange={(e) => setGroup(e.target.value)}
                className={`${controlClass} font-medium sm:w-56!`}
              >
                {GROUPS.map((g) => (
                  <option key={g.key} value={g.key}>
                    {g.label}
                  </option>
                ))}
              </select>
              <ViewToggle view={view} onChange={setView} />
            </div>
          }
        />

        <FilterForm
          activeCount={Object.values(applied).filter((v) => v.length > 0).length}
          className="grid grid-cols-2 lg:grid-cols-4"
          onSubmit={() => {
            const filters = { ...draft, search: draft.search.trim() };
            setDraft(filters);
            if (filterKey(filters) !== filterKey(applied)) setApplied(filters);
          }}
        >
          <Labeled label="File or customer name" className="col-span-2 sm:col-span-1">
            <SearchInput
              value={draft.search}
              onChange={(search) => setDraft({ ...draft, search })}
              placeholder="Search names"
            />
          </Labeled>
          {/* Not a <label>: it would re-click the menu button on every choice. */}
          <div className="col-span-2 sm:col-span-1 min-w-0">
            <span className="block text-[13px] font-medium text-slate-700 mb-1.5 dense:mb-1">Branch</span>
            {draft.corporation || branchesLoading ? (
              <div className={`${controlClass} flex items-center bg-slate-50! text-slate-500`}>
                <span className="truncate">
                  {draft.corporation ? `All in ${draft.corporation}` : "Loading branches..."}
                </span>
              </div>
            ) : (
              <SearchableSelect
                value={draft.branch || ALL_BRANCHES}
                onChange={(v) => setDraft({ ...draft, branch: v === ALL_BRANCHES ? "" : v })}
                options={[ALL_BRANCHES, ...branches]}
                className="[&>button]:h-11 dense:[&>button]:h-9 [&>button]:min-w-0"
              />
            )}
          </div>
          <Labeled label="Corporation" className="col-span-2 sm:col-span-1">
            <select
              value={draft.corporation}
              onChange={(e) => setDraft({ ...draft, corporation: e.target.value })}
              className={controlClass}
            >
              <option value="">All corporations</option>
              {corporations.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </Labeled>
          <div className="col-span-2 sm:col-span-1 min-w-0">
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
            className="col-span-2 sm:col-span-1"
          />
          <Labeled label="KYC risk" className="col-span-2 sm:col-span-1">
            <select
              value={draft.risk}
              onChange={(e) => setDraft({ ...draft, risk: e.target.value as RiskLevel | "" })}
              className={controlClass}
            >
              <option value="">All</option>
              {RISK_LEVEL_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </Labeled>
          <div className="col-span-2 flex gap-2.5 lg:justify-end">
            <Button
              type="submit"
              disabled={!filtersChanged}
              className="h-11 dense:h-9 flex-1 lg:flex-none px-8 disabled:bg-slate-100 disabled:text-slate-500 disabled:opacity-100 disabled:shadow-none"
            >
              Search
            </Button>
            {(filtersApplied || filtersChanged) && (
              <Button
                type="button"
                variant="outline"
                className="h-11 dense:h-9"
                onClick={() => {
                  setDraft(EMPTY_FILTERS);
                  if (filtersApplied) setApplied(EMPTY_FILTERS);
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
          <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
            {error ? (
              <p role="alert" className="px-5 py-4 text-sm text-red-600">
                {error}
              </p>
            ) : (
              <UploadsTable
                view={view}
                data={data}
                loading={loading}
                openId={openId}
                onOpen={(u) => setOpenId(u.doc_id)}
                selected={selected}
                onSelect={setSelected}
                showBranch
                emptyHint={filtersApplied ? "Try different filters or another group." : undefined}
                page={pageNumber}
                canPrev={canPrev}
                onPrev={prev}
                onNext={() => next(data?.next_cursor)}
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
            tagging={{ saving: savingTags, onToggle: (tag) => toggleTag(open, tag) }}
            keysDisabled={!!dialog}
            heightClass="xl:h-[calc(100dvh-19.75rem)] dense:xl:h-[calc(100dvh-16.25rem)]"
            onClose={() => setOpenId(null)}
            onPrev={openIndex > 0 ? () => setOpenId(items[openIndex - 1].doc_id) : undefined}
            onNext={openIndex < items.length - 1 ? () => setOpenId(items[openIndex + 1].doc_id) : undefined}
          />
        )}
      </div>
    </div>
  );
}

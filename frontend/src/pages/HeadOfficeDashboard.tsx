import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { useTabParam } from "../lib/useTabParam";
import { useCursorPagination } from "../lib/cursorPagination";
import { BrandToggle } from "../components/BrandToggle";
import { Dialog } from "../components/Dialog";
import { FileDropZone } from "../components/FileDropZone";
import { LazyThumbnail } from "../components/LazyThumbnail";
import { MemosPanel } from "../components/MemosPanel";
import { SearchableSelect } from "../components/SearchableSelect";
import { MultiSelect } from "../components/MultiSelect";
import { Dropdown } from "../components/Dropdown";
import { Spinner } from "../components/Spinner";
import { Sidebar, type SidebarNavItem } from "../components/Sidebar";
import { Badge, Button, Card, CursorPagination, Field, PageHeader, UploadCardSkeleton, inputClass } from "../components/ui";
import { DocumentsIcon, DotsVerticalIcon, DownloadIcon, MemoIcon, SearchIcon, ShieldIcon, UploadCloudIcon } from "../components/icons";
import { RiskBadge } from "../components/RiskBadge";
import { AboutUsButton } from "../components/AboutUsButton";
import {
  COMPLIANCE_TAG_OPTIONS,
  createHeadOfficeUpload,
  downloadUploadsZip,
  getHeadOfficeConfig,
  getUnreadMemoCount,
  getVisibleTransactionTypes,
  listHeadOfficeCorporations,
  listHeadOfficeUploads,
  listUploads,
  listUploadsCorporations,
  listVisibleBranches,
  markMemosRead,
  RISK_LEVEL_OPTIONS,
  updateComplianceTags,
  type Brand,
  type ComplianceTag,
  type HeadOfficeConfig,
  type HeadOfficeUploadsPage,
  type RiskLevel,
  type UploadsPage,
} from "../lib/api";

const MAX_FILE_SIZE = 50 * 1024 * 1024;
type Tab = "upload" | "uploads" | "memos" | "kyc";

// Liaison-Compliance gets a bonus read-only "Branch Uploads" tab (see
// backend/app/group_keys.py's is_liaison_compliance - same detection the
// Tkinter app used). Every other department only ever sees Upload + Memos.
function isLiaisonCompliance(department?: string, role?: string): boolean {
  const d = (department || "").toLowerCase();
  const r = (role || "").toLowerCase();
  return d.includes("liaison") || r.includes("liaison");
}

// Compliance watchlist tags only make sense for KYC records - same
// name-based detection BranchDashboard's requiresCustomerName uses.
function isKyc(transactionType: string): boolean {
  return transactionType.trim().toUpperCase().startsWith("KYC");
}

export function HeadOfficeDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const liaison = isLiaisonCompliance(user?.department, user?.role);
  const [tab, setTab] = useTabParam<Tab>("upload");
  const [brand, setBrand] = useState<Brand>("Brand A");
  const [unreadMemos, setUnreadMemos] = useState(0);

  useEffect(() => {
    getUnreadMemoCount("Brand A").then(setUnreadMemos).catch(() => {});
  }, []);

  async function handleLogout() {
    await signOut();
    navigate("/login");
  }

  function handleTabChange(next: Tab) {
    setTab(next);
    if (next === "memos" && unreadMemos > 0) {
      markMemosRead()
        .then(() => setUnreadMemos(0))
        .catch(() => {});
    }
  }

  const navItems: SidebarNavItem<Tab>[] = [
    { key: "upload", label: "Upload", icon: <UploadCloudIcon /> },
    { key: "uploads", label: "My Uploads", icon: <DocumentsIcon /> },
    { key: "memos", label: `Memos${unreadMemos > 0 ? ` (${unreadMemos})` : ""}`, icon: <MemoIcon /> },
    ...(liaison ? [{ key: "kyc" as Tab, label: "Branch Uploads", icon: <ShieldIcon /> }] : []),
  ];

  return (
    <div className="h-screen bg-slate-50 flex overflow-hidden">
      <Sidebar
        roleLabel="Head Office"
        subtitle={
          <>
            {user?.department ?? "Head Office"} &middot; {user?.username}
          </>
        }
        footerExtra={<AboutUsButton />}
        extra={
          <div className="px-5 py-4 border-b border-white/10">
            <p className="text-[11px] font-medium text-slate-500 mb-2">Brand</p>
            <BrandToggle brand={brand} onChange={setBrand} vertical />
          </div>
        }
        items={navItems}
        active={tab}
        onChange={handleTabChange}
        onLogout={handleLogout}
      />

      <main className="flex-1 min-w-0 p-6 lg:p-8 overflow-y-auto">
        <div className={`${tab === "uploads" || tab === "kyc" ? "max-w-5xl" : "max-w-3xl"} mx-auto space-y-5`}>
          {tab === "upload" && <UploadTab brand={brand} />}
          {tab === "uploads" && <MyUploadsTab brand={brand} />}
          {tab === "memos" && <MemosPanel canManage={false} brand="Brand A" />}
          {tab === "kyc" && liaison && <BranchKycTab brand={brand} />}
        </div>
      </main>
    </div>
  );
}

function UploadTab({ brand }: { brand: Brand }) {
  const [config, setConfig] = useState<HeadOfficeConfig | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);
  const [corporations, setCorporations] = useState<string[]>([]);
  const [corporation, setCorporation] = useState("");
  const [transactionType, setTransactionType] = useState("");
  const [subCategory, setSubCategory] = useState("");
  const [uploadedBy, setUploadedBy] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  useEffect(() => {
    getHeadOfficeConfig()
      .then((cfg) => {
        setConfig(cfg);
        setTransactionType(cfg.transactions[0] ?? "");
      })
      .catch(() => setConfigError("Could not load your department's document types"));
    listHeadOfficeCorporations()
      .then(setCorporations)
      .catch(() => {});
  }, []);

  const subOptions = useMemo(
    () => (config?.sub_categories?.[transactionType] ?? []) as string[],
    [config, transactionType]
  );

  useEffect(() => {
    setSubCategory(subOptions[0] ?? "");
  }, [subOptions]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!corporation) {
      setDialog({ kind: "error", title: "Missing Corporation", message: "Please select a corporation." });
      return;
    }
    if (!transactionType) {
      setDialog({ kind: "error", title: "Missing Document Type", message: "Please select a document type." });
      return;
    }
    if (subOptions.length > 0 && !subCategory) {
      setDialog({ kind: "error", title: "Missing Sub-Category", message: "Please select a sub-category." });
      return;
    }
    if (!uploadedBy.trim()) {
      setDialog({ kind: "error", title: "Missing Name", message: "Please enter your name." });
      return;
    }
    if (files.length === 0) {
      setDialog({ kind: "error", title: "No Files Selected", message: "Please choose at least one file." });
      return;
    }

    setProgress({ done: 0, total: files.length });
    try {
      for (let i = 0; i < files.length; i++) {
        await createHeadOfficeUpload({
          corporation,
          transaction_type: transactionType,
          sub_category: subOptions.length > 0 ? subCategory : undefined,
          uploaded_by: uploadedBy.trim(),
          brand,
          file: files[i],
        });
        setProgress({ done: i + 1, total: files.length });
      }
      setDialog({ kind: "success", title: "Upload Successful", message: `Uploaded ${files.length} file(s).` });
      setFiles([]);
    } catch {
      setDialog({
        kind: "error",
        title: "Upload Failed",
        message: "Upload failed partway through. Please check and retry any missing files.",
      });
    } finally {
      setProgress(null);
    }
  }

  return (
    <Card className="p-0 overflow-hidden">
      <form onSubmit={handleSubmit} className="p-6 space-y-5">
        {dialog && (
          <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
        )}

        <div className="flex items-center gap-2.5 justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-red-50 text-red-600 flex items-center justify-center shrink-0 text-lg">
              {config?.icon || <UploadCloudIcon />}
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Upload Document</h2>
              <p className="text-xs text-slate-400">{config?.department ?? "Loading your department..."}</p>
            </div>
          </div>
          <Badge tone="red">{brand}</Badge>
        </div>

        {configError && <p className="text-sm text-red-600">{configError}</p>}

        <Field label="Corporation">
          <SearchableSelect
            value={corporation}
            onChange={setCorporation}
            options={corporations}
            placeholder="Select corporation"
            className="w-full"
          />
        </Field>

        <Field label="Document Type">
          <select
            value={transactionType}
            onChange={(e) => setTransactionType(e.target.value)}
            disabled={!config}
            className={`${inputClass} disabled:opacity-50`}
          >
            {(config?.transactions ?? []).map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </Field>

        {subOptions.length > 0 && (
          <Field label="Sub-Category">
            <select
              value={subCategory}
              onChange={(e) => setSubCategory(e.target.value)}
              className={inputClass}
            >
              {subOptions.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </Field>
        )}

        <Field label="Your Name">
          <input
            value={uploadedBy}
            onChange={(e) => setUploadedBy(e.target.value)}
            placeholder="Enter your name"
            className={inputClass}
          />
        </Field>

        <Field label="Files">
          <FileDropZone files={files} onChange={setFiles} maxFileSize={MAX_FILE_SIZE} />
        </Field>

        {progress && (
          <div className="flex items-center gap-2 text-sm text-slate-600 bg-slate-50 rounded-xl px-3.5 py-2.5">
            <Spinner size={16} className="text-red-500" />
            Uploading {progress.done}/{progress.total}...
          </div>
        )}

        <Button type="submit" disabled={!!progress || !config} icon={<UploadCloudIcon className="w-4 h-4" />}>
          {progress ? "Uploading..." : "Upload"}
        </Button>
      </form>
    </Card>
  );
}

function MyUploadsTab({ brand }: { brand: Brand }) {
  const [search, setSearch] = useState("");
  const resetKey = `${brand}|${search}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<HeadOfficeUploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(null);
    setLoading(true);
    // department isn't passed here - the backend pins a head_office
    // account to its own department regardless, so this only ever shows
    // what this account itself is allowed to file.
    listHeadOfficeUploads({ brand, search: search || undefined, cursor, page_size: 10 })
      .then(setData)
      .catch(() => setError("Could not load your uploads"))
      .finally(() => setLoading(false));
  }, [brand, search, cursor]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="My Uploads"
        description="Documents you've filed for your department"
        actions={<Badge tone="red">{brand}</Badge>}
      />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Search" className="flex-1 min-w-[12rem]">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filename, corporation or uploaded by..."
            className={`${inputClass} py-1.5`}
          />
        </Field>
      </Card>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {loading && !data && <UploadCardSkeleton thumbnailSize={56} metaCount={4} />}
      {data && (
        <div className="space-y-3">
          {loading && (
            <div className="flex items-center gap-2 text-xs text-slate-400 px-1">
              <Spinner size={14} />
              Updating...
            </div>
          )}

          {data.items.map((u) => (
            <div
              key={u.doc_id}
              className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04)] p-4 flex items-center gap-4"
            >
              <LazyThumbnail src={u.file_url} alt={u.filename} size={56} />
              <div className="flex-1 min-w-0 space-y-1">
                <p className="font-semibold text-slate-900 truncate">{u.filename}</p>
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                  <span>
                    Corporation <span className="text-slate-700 font-medium">{u.corporation}</span>
                  </span>
                  <span>
                    Type <span className="text-slate-700 font-medium">{u.transaction_type}</span>
                  </span>
                  <span>
                    Uploaded By <span className="text-slate-700 font-medium">{u.uploaded_by}</span>
                  </span>
                </div>
              </div>
              <a
                href={u.file_url}
                target="_blank"
                rel="noreferrer"
                className="text-red-600 hover:underline font-medium text-sm shrink-0"
              >
                View
              </a>
            </div>
          ))}
          {data.items.length === 0 && (
            <Card>
              <p className="text-sm text-slate-400 text-center py-4">No uploads found.</p>
            </Card>
          )}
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
  );
}

const GROUPS = [
  { key: "group1", label: "Group 1" },
  { key: "group2", label: "Group 2" },
  { key: "group3", label: "Group 3" },
  { key: "global_reliance", label: "Global Reliance" },
];

const ALL_BRANCHES = "All Branches";

interface KycFilters {
  branch: string;
  corporation: string;
  transactionTypes: string[];
  search: string;
  dateFrom: string;
  dateTo: string;
  riskFilter: RiskLevel | "";
}
const EMPTY_KYC_FILTERS: KycFilters = {
  branch: "",
  corporation: "",
  transactionTypes: [],
  search: "",
  dateFrom: "",
  dateTo: "",
  riskFilter: "",
};

function BranchKycTab({ brand }: { brand: Brand }) {
  const [group, setGroup] = useState("group1");
  const [branches, setBranches] = useState<string[]>([]);
  const [branchesLoading, setBranchesLoading] = useState(true);
  const [corporations, setCorporations] = useState<string[]>([]);
  const [types, setTypes] = useState<string[]>([]);
  const [draft, setDraft] = useState<KycFilters>(EMPTY_KYC_FILTERS);
  const [applied, setApplied] = useState<KycFilters>(EMPTY_KYC_FILTERS);
  const resetKey = `${brand}|${group}|${applied.branch}|${applied.corporation}|${applied.transactionTypes.join(",")}|${applied.search}|${applied.dateFrom}|${applied.dateTo}|${applied.riskFilter}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<UploadsPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [downloadingZip, setDownloadingZip] = useState(false);
  const [downloadProgress, setDownloadProgress] = useState<number | null>(null);

  useEffect(() => {
    setBranchesLoading(true);
    listVisibleBranches(brand, group)
      .then(setBranches)
      .catch(() => setError("Could not load branches for this group"))
      .finally(() => setBranchesLoading(false));
    setDraft(EMPTY_KYC_FILTERS);
    setApplied(EMPTY_KYC_FILTERS);
  }, [group, brand]);

  // Corporation and transaction-type options depend on which group is
  // selected (same group->corporation/type mapping the rest of the app
  // uses) - already cleared above when group/brand changes.
  useEffect(() => {
    listUploadsCorporations(group)
      .then(setCorporations)
      .catch(() => setCorporations([]));
  }, [group]);

  useEffect(() => {
    getVisibleTransactionTypes(brand, group)
      .then((res) => setTypes(res.types))
      .catch(() => setTypes([]));
  }, [brand, group]);

  const [savingTags, setSavingTags] = useState<string | null>(null);
  const [openTagMenuFor, setOpenTagMenuFor] = useState<string | null>(null);

  async function toggleComplianceTag(docId: string, currentTags: ComplianceTag[], tag: ComplianceTag) {
    const nextTags = currentTags.includes(tag) ? currentTags.filter((t) => t !== tag) : [...currentTags, tag];
    setSavingTags(docId);
    try {
      await updateComplianceTags(docId, nextTags);
      setData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((it) => (it.doc_id === docId ? { ...it, compliance_tags: nextTags } : it)),
            }
          : prev
      );
    } catch {
      setError("Could not update compliance tags");
    } finally {
      setSavingTags(null);
    }
  }

  function fetchPage() {
    setLoading(true);
    setError(null);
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
      start_date: applied.dateFrom || undefined,
      end_date: applied.dateTo || undefined,
      risk_level: applied.riskFilter || undefined,
      cursor,
      page_size: 10,
    })
      .then(setData)
      .catch(() => setError("Could not load uploads"))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    setSelected(new Set());
    fetchPage();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand, group, applied, cursor]);

  function toggleSelect(docId: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(docId)) next.delete(docId);
      else next.add(docId);
      return next;
    });
  }

  function toggleSelectAll() {
    if (!data) return;
    setSelected((prev) =>
      prev.size === data.items.length ? new Set() : new Set(data.items.map((i) => i.doc_id))
    );
  }

  async function handleDownloadSelected() {
    setDownloadingZip(true);
    setDownloadProgress(0);
    try {
      await downloadUploadsZip(Array.from(selected), setDownloadProgress);
    } catch {
      setError("Could not download the selected upload(s).");
    } finally {
      setDownloadingZip(false);
      setDownloadProgress(null);
    }
  }

  function runSearch() {
    setApplied(draft);
  }

  function resetFilters() {
    setDraft(EMPTY_KYC_FILTERS);
    setApplied(EMPTY_KYC_FILTERS);
  }

  return (
    <div className={`space-y-5 ${selected.size > 0 ? "pb-20" : ""}`}>
      <PageHeader
        title="Branch Uploads"
        description="Read-only view of branch uploads for compliance review"
        actions={<Badge tone="red">{brand}</Badge>}
      />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Search" className="flex-1 min-w-[14rem]">
          <input
            type="text"
            value={draft.search}
            onChange={(e) => setDraft({ ...draft, search: e.target.value })}
            onKeyDown={(e) => e.key === "Enter" && runSearch()}
            placeholder="File name or customer name..."
            className={`${inputClass} py-1.5`}
          />
        </Field>
        <Field label="Group">
          <select
            value={group}
            onChange={(e) => setGroup(e.target.value)}
            className={`${inputClass} py-1.5`}
          >
            {GROUPS.map((g) => (
              <option key={g.key} value={g.key}>
                {g.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Branch" className="flex-1 min-w-[12rem]">
          {draft.corporation ? (
            <div className={`${inputClass} py-1.5 text-slate-400`}>All branches in {draft.corporation}</div>
          ) : branchesLoading ? (
            <div className="flex items-center gap-2 text-slate-400 text-sm px-3 py-1.5">
              <Spinner size={16} />
              Loading branches...
            </div>
          ) : (
            <SearchableSelect
              value={draft.branch || ALL_BRANCHES}
              onChange={(v) => setDraft({ ...draft, branch: v === ALL_BRANCHES ? "" : v })}
              options={[ALL_BRANCHES, ...branches]}
              placeholder="All Branches"
            />
          )}
        </Field>
        <Field label="Corporation" className="flex-1 min-w-[12rem]">
          <select
            value={draft.corporation}
            onChange={(e) => setDraft({ ...draft, corporation: e.target.value })}
            className={`${inputClass} py-1.5`}
          >
            <option value="">All</option>
            {corporations.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Transaction Type" className="flex-1 min-w-[12rem]">
          <MultiSelect
            values={draft.transactionTypes}
            onChange={(v) => setDraft({ ...draft, transactionTypes: v })}
            options={types}
            placeholder="All"
          />
        </Field>
        <Field label="From">
          <input
            type="date"
            value={draft.dateFrom}
            onChange={(e) => setDraft({ ...draft, dateFrom: e.target.value })}
            max={draft.dateTo || undefined}
            className={`${inputClass} py-1.5`}
          />
        </Field>
        <Field label="To">
          <input
            type="date"
            value={draft.dateTo}
            onChange={(e) => setDraft({ ...draft, dateTo: e.target.value })}
            min={draft.dateFrom || undefined}
            className={`${inputClass} py-1.5`}
          />
        </Field>
        <Field label="KYC Risk">
          <select
            value={draft.riskFilter}
            onChange={(e) => setDraft({ ...draft, riskFilter: e.target.value as RiskLevel | "" })}
            className={`${inputClass} py-1.5`}
          >
            <option value="">All</option>
            {RISK_LEVEL_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </Field>
        <div className="flex items-center gap-2">
          <Button onClick={runSearch} icon={<SearchIcon className="w-3.5 h-3.5" />}>
            Search
          </Button>
          <Button variant="secondary" onClick={resetFilters}>
            Reset
          </Button>
        </div>
      </Card>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {branches.length === 0 && !error && !branchesLoading && (
        <p className="text-sm text-slate-400">No branches visible for this group.</p>
      )}

      {loading && !data && <UploadCardSkeleton thumbnailSize={56} metaCount={4} showBadge={false} />}
      {data && (
        <div className="space-y-3">
          {data.items.length > 0 && (
            <label className="flex items-center gap-2 text-xs text-slate-500 px-1 select-none cursor-pointer">
              <input
                type="checkbox"
                checked={selected.size === data.items.length}
                onChange={toggleSelectAll}
                className="w-4 h-4 accent-red-600"
              />
              Select all on this page
            </label>
          )}

          {data.items.map((u) => (
            <div
              key={u.doc_id}
              className="bg-white rounded-2xl border border-slate-200/80 p-4 flex items-center gap-4"
            >
              <LazyThumbnail src={u.image_url} alt={u.filename} size={56} />
              <div className="flex-1 min-w-0 space-y-1">
                <p className="font-semibold text-slate-900 truncate flex items-center gap-2">
                  {u.filename}
                  {u.risk_level && <RiskBadge level={u.risk_level} />}
                </p>
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                  <span>
                    Branch <span className="text-slate-700 font-medium">{u.branch}</span>
                  </span>
                  <span>
                    Corporation <span className="text-slate-700 font-medium">{u.corporations}</span>
                  </span>
                  <span>
                    Type <span className="text-slate-700 font-medium">{u.transaction_type}</span>
                  </span>
                  {u.customer_transaction_type && (
                    <span>
                      For <span className="text-slate-700 font-medium">{u.customer_transaction_type}</span>
                    </span>
                  )}
                  {u.customer_name && (
                    <span>
                      Customer <span className="text-slate-700 font-medium">{u.customer_name}</span>
                    </span>
                  )}
                  <span>
                    Uploaded By <span className="text-slate-700 font-medium">{u.uploaded_by}</span>
                  </span>
                </div>
                {isKyc(u.transaction_type) && (u.compliance_tags ?? []).length > 0 && (
                  <div className="pt-1.5 flex flex-wrap items-center gap-1.5">
                    {(u.compliance_tags ?? []).map((tag) => (
                      <span
                        key={tag}
                        className="inline-flex items-center text-xs font-semibold px-2.5 py-1 rounded-full bg-red-600 text-white"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-2 shrink-0 border-l border-slate-100 pl-4">
                <input
                  type="checkbox"
                  checked={selected.has(u.doc_id)}
                  onChange={() => toggleSelect(u.doc_id)}
                  className="w-4 h-4 accent-red-600"
                />
                {isKyc(u.transaction_type) && (
                  <Dropdown
                    open={openTagMenuFor === u.doc_id}
                    onOpenChange={(o) => setOpenTagMenuFor(o ? u.doc_id : null)}
                    trigger={
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 border border-slate-300 rounded-full px-2 py-1">
                        <DotsVerticalIcon className="w-3.5 h-3.5" />
                        Tags
                      </span>
                    }
                    panelClassName="p-2.5 w-56"
                  >
                    {() => (
                      <div className="flex flex-col gap-2">
                        {COMPLIANCE_TAG_OPTIONS.map((tag) => {
                          const active = (u.compliance_tags ?? []).includes(tag);
                          return (
                            <label
                              key={tag}
                              className="flex items-center gap-1.5 text-xs font-medium text-slate-600 cursor-pointer"
                            >
                              <input
                                type="checkbox"
                                checked={active}
                                disabled={savingTags === u.doc_id}
                                onChange={() => toggleComplianceTag(u.doc_id, u.compliance_tags ?? [], tag)}
                                className="rounded border-slate-300 text-red-600 focus:ring-red-500"
                              />
                              {tag}
                            </label>
                          );
                        })}
                      </div>
                    )}
                  </Dropdown>
                )}
              </div>
            </div>
          ))}
          {data.items.length === 0 && (
            <Card>
              <p className="text-sm text-slate-400 text-center py-4">No uploads found for this branch.</p>
            </Card>
          )}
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

      {/* Floating bulk-download bar - fixed so it stays reachable while
          scrolling a long filtered result list instead of needing an inline
          bar at the top that scrolls out of view. */}
      {selected.size > 0 && (
        <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-40 w-[calc(100%-2.5rem)] max-w-2xl">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl shadow-slate-900/10 px-5 py-3.5 flex items-center gap-4 relative overflow-hidden">
            <span className="text-sm font-semibold text-slate-700">{selected.size} selected</span>
            <button
              type="button"
              onClick={toggleSelectAll}
              className="text-xs font-medium text-slate-500 hover:text-slate-800"
            >
              {data && selected.size === data.items.length ? "Deselect all" : "Select all on page"}
            </button>
            <div className="ml-auto flex items-center gap-3">
              {selected.size > 50 && <span className="text-xs text-amber-600">Max 50 at a time</span>}
              <Button
                size="sm"
                icon={<DownloadIcon className="w-3.5 h-3.5" />}
                loading={downloadingZip}
                disabled={selected.size > 50}
                onClick={handleDownloadSelected}
              >
                {downloadingZip
                  ? downloadProgress != null
                    ? `Downloading ${downloadProgress}%`
                    : "Downloading..."
                  : `Download Selected (${selected.size})`}
              </Button>
            </div>
            {downloadingZip && (
              <div className="absolute left-0 right-0 bottom-0 h-1 bg-slate-100">
                <div
                  className={`h-full bg-red-500 ${
                    downloadProgress == null ? "animate-pulse w-full" : "transition-all duration-150"
                  }`}
                  style={downloadProgress != null ? { width: `${downloadProgress}%` } : undefined}
                />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

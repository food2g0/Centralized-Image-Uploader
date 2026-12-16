import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { useTabParam } from "../lib/useTabParam";
import { useCursorPagination } from "../lib/cursorPagination";
import { formatManilaDateTime } from "../lib/date";
import { AboutUsButton } from "../components/AboutUsButton";
import { BranchActivityPanel } from "../components/BranchActivityPanel";
import { BrandToggle } from "../components/BrandToggle";
import { DailyReportCard } from "../components/DailyReportCard";
import { ConfirmDialog, Dialog } from "../components/Dialog";
import { LazyThumbnail } from "../components/LazyThumbnail";
import { MemosPanel } from "../components/MemosPanel";
import { PasswordInput } from "../components/PasswordInput";
import { ReconciliationBanner } from "../components/ReconciliationBanner";
import { RiskBadge } from "../components/RiskBadge";
import { SearchableSelect } from "../components/SearchableSelect";
import { MultiSelect } from "../components/MultiSelect";
import { ActionMenu } from "../components/ActionMenu";
import { Spinner } from "../components/Spinner";
import { Sidebar, type SidebarNavItem } from "../components/Sidebar";
import {
  ActivityIcon,
  AlertIcon,
  AuditIcon,
  BuildingIcon,
  CheckIcon,
  DocumentsIcon,
  DownloadIcon,
  FilterIcon,
  MemoIcon,
  PlusIcon,
  SearchIcon,
  TrashIcon,
  UsersIcon,
} from "../components/icons";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Modal,
  PageHeader,
  CursorPagination,
  Pagination,
  TableSkeleton,
  UploadCardSkeleton,
  inputClass,
} from "../components/ui";
import {
  AUDIT_ACTIONS,
  createBranchAccount,
  decideDeleteRequest,
  reviewDeleteRequest,
  deleteBranchAccount,
  downloadUploadsZip,
  getAuditLog,
  getPendingDeleteRequestCount,
  getUnreadMemoCount,
  getVisibleTransactionTypes,
  listBranchAccounts,
  listClosedBranches,
  listDeletedUploads,
  listDeleteRequests,
  listHeadOfficeDepartmentConfig,
  listHeadOfficeDepartments,
  listHeadOfficeUploads,
  listScopedCorporations,
  listUnregisteredBranches,
  listUploads,
  listVisibleBranches,
  markMemosRead,
  setBranchClosed,
  setBranchRegistered,
  updateBranchAccount,
  updateUpload,
  type AuditPage,
  type Brand,
  type BranchAccount,
  type DeletedUploadsPage,
  type DeleteRequest,
  type HeadOfficeDepartmentConfig,
  type UploadRecord,
  type UploadsPage,
} from "../lib/api";

type Tab = "uploads" | "deleteRequests" | "deletedUploads" | "memos" | "headoffice" | "activity" | "accounts" | "audit";

// Customer name/risk/compliance tags only make sense for KYC records - same
// name-based detection BranchDashboard's requiresCustomerName uses.
function isKyc(transactionType: string): boolean {
  return transactionType.trim().toUpperCase().startsWith("KYC");
}

// "Both"-brand admins and supervisors can toggle freely; a single-brand
// admin is actually confined server-side too (see admin_brand_allowed in
// the backend), so the toggle only ever offers the one brand they're
// allowed to pick. Supervisor is unscoped the same way super_admin is -
// its own stored `brand` field (if any) doesn't restrict it at all.
function allowedBrandsFor(user: { user_type?: string; brand?: string } | null | undefined): Brand[] {
  if (user?.user_type === "supervisor") return ["Brand A", "Brand B"];
  if (user?.brand === "Brand A" || user?.brand === "Brand B") return [user.brand];
  return ["Brand A", "Brand B"];
}

export function AdminDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useTabParam<Tab>("uploads");
  const allowedBrands = allowedBrandsFor(user);
  const [brand, setBrand] = useState<Brand>(allowedBrands[0]);
  const [unreadMemos, setUnreadMemos] = useState(0);
  const [pendingDeleteRequests, setPendingDeleteRequests] = useState(0);

  // user may not be loaded yet on first render (cached-user hydration) -
  // once it is, snap the toggle to a brand this account is actually
  // allowed to use instead of staying on whatever the initial guess was.
  useEffect(() => {
    if (!allowedBrands.includes(brand)) setBrand(allowedBrands[0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.brand, user?.user_type]);

  useEffect(() => {
    getUnreadMemoCount(brand).then(setUnreadMemos).catch(() => {});
  }, [brand]);

  function refreshPendingDeleteCount() {
    // Not filtered by the brand toggle - this should flag a pending
    // request from either brand, not just whichever one happens to be
    // selected right now.
    getPendingDeleteRequestCount()
      .then(setPendingDeleteRequests)
      .catch(() => {});
  }

  useEffect(() => {
    refreshPendingDeleteCount();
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
    { key: "uploads", label: "Branch Uploads", icon: <DocumentsIcon /> },
    {
      key: "deleteRequests",
      label: `Delete Requests${pendingDeleteRequests > 0 ? ` (${pendingDeleteRequests})` : ""}`,
      icon: <TrashIcon />,
    },
    { key: "deletedUploads", label: "Deleted Records", icon: <AlertIcon /> },
    { key: "memos", label: `Memos${unreadMemos > 0 ? ` (${unreadMemos})` : ""}`, icon: <MemoIcon /> },
    { key: "headoffice", label: "Head Office", icon: <BuildingIcon /> },
    { key: "activity", label: "Branch Activity", icon: <ActivityIcon /> },
    { key: "accounts", label: "Branch Accounts", icon: <UsersIcon /> },
    { key: "audit", label: "Audit Trail", icon: <AuditIcon /> },
  ];

  return (
    <div className="h-screen bg-slate-50 flex overflow-hidden">
      <Sidebar
        roleLabel="Admin"
        subtitle={
          <>
            {user?.group ?? "Admin"} &middot; {user?.display_name ?? user?.username}
          </>
        }
        footerExtra={<AboutUsButton />}
        extra={
          <div className="px-5 py-4 border-b border-white/10">
            <p className="text-[11px] font-medium text-slate-500 mb-2">Brand</p>
            <BrandToggle brand={brand} onChange={setBrand} vertical options={allowedBrands} />
          </div>
        }
        items={navItems}
        active={tab}
        onChange={handleTabChange}
        onLogout={handleLogout}
      />

      <main className="flex-1 min-w-0 p-6 lg:p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-5">
          {tab === "uploads" && <UploadsTab brand={brand} />}
          {tab === "deleteRequests" && (
            <DeleteRequestsTab brand={brand} onDecided={refreshPendingDeleteCount} />
          )}
          {tab === "deletedUploads" && <DeletedUploadsTab brand={brand} />}
          {tab === "memos" && <MemosPanel canManage brand={brand} />}
          {tab === "headoffice" && <HeadOfficeUploadsTab brand={brand} />}
          {tab === "activity" && <BranchActivityPanel brand={brand} />}
          {tab === "accounts" && <AccountsTab />}
          {tab === "audit" && <AuditTab brand={brand} />}
        </div>
      </main>
    </div>
  );
}

// A plain, quiet tag for transaction type - type doesn't carry a
// good/bad/urgent meaning, so it doesn't need its own color per value.
const TYPE_TAG_CLASS = "bg-slate-100 text-slate-600";

interface Filters {
  transactionTypes: string[];
  search: string;
  startDate: string;
  endDate: string;
}
const EMPTY_FILTERS: Filters = { transactionTypes: [], search: "", startDate: "", endDate: "" };

function UploadsTab({ brand }: { brand: Brand }) {
  const [branches, setBranches] = useState<string[]>([]);
  const [branch, setBranch] = useState("");
  const [branchesLoading, setBranchesLoading] = useState(true);
  const [unregisteredBranches, setUnregisteredBranches] = useState<Set<string>>(new Set());
  const [types, setTypes] = useState<string[]>([]);
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<Filters>(EMPTY_FILTERS);
  const [filtersOpen, setFiltersOpen] = useState(true);
  const resetKey = `${branch}|${brand}|${applied.transactionTypes.join(",")}|${applied.search}|${applied.startDate}|${applied.endDate}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<UploadsPage | null>(null);
  const [uploadsLoading, setUploadsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editFilename, setEditFilename] = useState("");
  const [editDate, setEditDate] = useState("");
  const [editOriginal, setEditOriginal] = useState<{ filename: string; date: string } | null>(null);
  const [cancelingEdit, setCancelingEdit] = useState(false);
  const [savingEdit, setSavingEdit] = useState(false);
  const [downloadingZip, setDownloadingZip] = useState(false);

  // Brand changed: reload this admin's visible branch list and reset selection.
  useEffect(() => {
    setBranchesLoading(true);
    listVisibleBranches(brand)
      .then((list) => {
        setBranches(list);
        setBranch((prev) => (list.includes(prev) ? prev : list[0] ?? ""));
      })
      .catch(() => setError("Could not load branches"))
      .finally(() => setBranchesLoading(false));
    listUnregisteredBranches(brand)
      .then((list) => setUnregisteredBranches(new Set(list)))
      .catch(() => {});
    setDraft(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
  }, [brand]);

  useEffect(() => {
    getVisibleTransactionTypes(brand)
      .then((res) => setTypes(res.types))
      .catch(() => {});
  }, [brand]);

  function fetchPage() {
    if (!branch) return;
    setError(null);
    setUploadsLoading(true);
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
      .then(setData)
      .catch(() => setError("Could not load uploads"))
      .finally(() => setUploadsLoading(false));
  }

  useEffect(() => {
    setSelected(new Set());
    fetchPage();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [branch, brand, applied, cursor]);

  function applyFilters() {
    setApplied(draft);
  }

  function resetFilters() {
    setDraft(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
  }

  const activeFilterChips: string[] = [];
  if (applied.transactionTypes.length) activeFilterChips.push(`Type: ${applied.transactionTypes.join(", ")}`);
  if (applied.search) activeFilterChips.push(`Search: "${applied.search}"`);
  if (applied.startDate) activeFilterChips.push(`From: ${applied.startDate}`);
  if (applied.endDate) activeFilterChips.push(`To: ${applied.endDate}`);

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
    try {
      await downloadUploadsZip(Array.from(selected));
    } catch {
      setDialog({ kind: "error", title: "Download Failed", message: "Could not download the selected upload(s)." });
    } finally {
      setDownloadingZip(false);
    }
  }

  function startEdit(u: UploadRecord) {
    setEditingId(u.doc_id);
    setEditFilename(u.filename);
    setEditDate(u.date);
    setEditOriginal({ filename: u.filename, date: u.date });
  }

  function requestCancelEdit() {
    const dirty = editOriginal && (editFilename.trim() !== editOriginal.filename || editDate !== editOriginal.date);
    if (dirty) {
      setCancelingEdit(true);
    } else {
      setEditingId(null);
    }
  }

  async function saveEdit(docId: string) {
    const filename = editFilename.trim();
    if (!filename || !editDate) return;
    setSavingEdit(true);
    try {
      await updateUpload(docId, { filename, date: editDate });
      setEditingId(null);
      fetchPage();
      setDialog({ kind: "success", title: "Updated", message: "Upload's filename and transaction date were saved." });
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update this upload." });
    } finally {
      setSavingEdit(false);
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {cancelingEdit && (
        <ConfirmDialog
          title="Discard Changes"
          message="You've made changes to the filename or transaction date that haven't been saved. Discard them?"
          confirmLabel="Discard"
          onConfirm={() => {
            setCancelingEdit(false);
            setEditingId(null);
          }}
          onCancel={() => setCancelingEdit(false)}
        />
      )}

      <PageHeader
        title="Branch Uploads"
        actions={
          <>
            {branchesLoading ? (
              <div className="flex items-center gap-2 text-slate-400 text-sm px-3 py-1.5">
                <Spinner size={16} />
                Loading branches...
              </div>
            ) : (
              <SearchableSelect
                value={branch}
                onChange={setBranch}
                options={branches}
                placeholder="Select branch"
                tagged={unregisteredBranches}
              />
            )}
            <Badge tone="red">{brand}</Badge>
          </>
        }
      />

      <ReconciliationBanner branch={branch} brand={brand} />

      <DailyReportCard branch={branch} brand={brand} />

      {/* Filters */}
      <Card padded={false} className="overflow-hidden">
        <button
          onClick={() => setFiltersOpen((o) => !o)}
          className="w-full flex items-center justify-between px-4 py-3.5 bg-slate-900 text-white text-sm font-semibold"
        >
          <span className="flex items-center gap-2">
            <FilterIcon className="w-4 h-4" />
            Filters
          </span>
          <span className="text-xs font-normal text-slate-300">{filtersOpen ? "Hide" : "Show"}</span>
        </button>

        <div className="px-4 py-2.5 border-b border-slate-100 text-xs text-slate-500">
          {activeFilterChips.length === 0 ? (
            "No active filters"
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {activeFilterChips.map((chip) => (
                <span key={chip} className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
                  {chip}
                </span>
              ))}
            </div>
          )}
        </div>

        {filtersOpen && (
          <div className="p-4 space-y-4">
            <div>
              <p className="text-xs font-medium text-slate-500 mb-2">Search &amp; filter</p>
              <div className="flex flex-wrap gap-3">
                <Field label="Type" className="w-auto">
                  <MultiSelect
                    values={draft.transactionTypes}
                    onChange={(v) => setDraft({ ...draft, transactionTypes: v })}
                    options={types}
                    placeholder="All"
                  />
                </Field>
                <Field label="Search" className="flex-1 min-w-[12rem]">
                  <input
                    value={draft.search}
                    onChange={(e) => setDraft({ ...draft, search: e.target.value })}
                    placeholder="Enter filename..."
                    className={`${inputClass} py-1.5`}
                  />
                </Field>
              </div>
            </div>

            <div>
              <p className="text-xs font-medium text-slate-500 mb-2">Date range</p>
              <div className="flex flex-wrap gap-3">
                <Field label="From" className="w-auto">
                  <input
                    type="date"
                    value={draft.startDate}
                    onChange={(e) => setDraft({ ...draft, startDate: e.target.value })}
                    className={`${inputClass} py-1.5`}
                  />
                </Field>
                <Field label="To" className="w-auto">
                  <input
                    type="date"
                    value={draft.endDate}
                    onChange={(e) => setDraft({ ...draft, endDate: e.target.value })}
                    className={`${inputClass} py-1.5`}
                  />
                </Field>
              </div>
            </div>

            <div className="flex gap-2 pt-1">
              <Button onClick={applyFilters}>Apply Filters</Button>
              <Button variant="secondary" onClick={resetFilters}>
                Reset Filters
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* Bulk action bar */}
      {selected.size > 0 && (
        <Card className="!py-3 flex items-center justify-between">
          <span className="text-sm text-slate-600">{selected.size} selected</span>
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              icon={<DownloadIcon className="w-3.5 h-3.5" />}
              loading={downloadingZip}
              disabled={selected.size > 50}
              onClick={handleDownloadSelected}
            >
              {downloadingZip ? "Zipping..." : `Download Selected (${selected.size})`}
            </Button>
          </div>
        </Card>
      )}
      {selected.size > 50 && (
        <p className="text-xs text-amber-600 -mt-2">Download is limited to 50 files at a time - deselect some to download.</p>
      )}

      {error && <p className="text-sm text-red-600">{error}</p>}
      {!branch && !error && <p className="text-sm text-slate-400">No branches visible for this group/brand.</p>}

      {/* Card list */}
      {uploadsLoading && !data && <UploadCardSkeleton thumbnailSize={64} metaCount={5} />}
      {data && (
        <div className="space-y-3">
          {uploadsLoading && (
            <div className="flex items-center gap-2 text-xs text-slate-400 px-1">
              <Spinner size={14} />
              Updating...
            </div>
          )}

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
              className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04)] p-4 flex items-center gap-4 hover:shadow-md hover:border-slate-300 transition-all"
            >
              <LazyThumbnail src={u.image_url} alt={u.filename} size={64} />

              <div className="flex-1 min-w-0 space-y-2">
                {editingId === u.doc_id ? (
                  <input
                    value={editFilename}
                    onChange={(e) => setEditFilename(e.target.value)}
                    autoFocus
                    className="border border-slate-300 rounded-lg px-2 py-1 text-sm font-semibold w-full"
                  />
                ) : (
                  <p className="font-semibold text-slate-900 truncate">{u.filename}</p>
                )}

                <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500">
                  <span>
                    Branch <span className="text-slate-700 font-medium">{u.branch}</span>
                  </span>
                  <span>
                    Corporation <span className="text-slate-700 font-medium">{u.corporations}</span>
                  </span>
                  <span>
                    Uploaded By <span className="text-slate-700 font-medium">{u.uploaded_by}</span>
                  </span>
                  {isKyc(u.transaction_type) && u.customer_name && (
                    <span className="flex items-center gap-1.5">
                      Customer <span className="text-slate-700 font-medium">{u.customer_name}</span>
                      {u.risk_level && <RiskBadge level={u.risk_level} />}
                    </span>
                  )}
                  <span className="flex items-center gap-1.5">
                    Transaction Date{" "}
                    {editingId === u.doc_id ? (
                      <input
                        type="date"
                        value={editDate}
                        onChange={(e) => setEditDate(e.target.value)}
                        disabled={savingEdit}
                        className="border border-slate-300 rounded-lg px-1.5 py-0.5 text-xs font-medium text-slate-700"
                      />
                    ) : (
                      <span className="text-slate-700 font-medium">{u.date}</span>
                    )}
                  </span>
                  <span>
                    Date Uploaded{" "}
                    <span className="text-slate-700 font-medium">
                      {formatManilaDateTime(u.timestamp)}
                    </span>
                  </span>
                </div>

                <div className="flex items-center gap-1.5 text-xs text-slate-500">
                  Transaction Type:
                  <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${TYPE_TAG_CLASS}`}>
                    {u.transaction_type}
                  </span>
                </div>

                {isKyc(u.transaction_type) && (u.compliance_tags ?? []).length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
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

                {editingId === u.doc_id && (
                  <div className="flex items-center gap-2 pt-1">
                    <Button
                      variant="primary"
                      size="sm"
                      icon={<CheckIcon className="w-3.5 h-3.5" />}
                      onClick={() => saveEdit(u.doc_id)}
                      loading={savingEdit}
                    >
                      Save Changes
                    </Button>
                    <Button variant="secondary" size="sm" onClick={requestCancelEdit} disabled={savingEdit}>
                      Cancel
                    </Button>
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
                <ActionMenu items={[{ label: "Edit", onClick: () => startEdit(u) }]} />
              </div>
            </div>
          ))}

          {data.items.length === 0 && (
            <Card>
              <EmptyState icon={<DocumentsIcon className="w-5 h-5 text-slate-400" />} title="No uploads found" />
            </Card>
          )}

          <CursorPagination
            page={pageNumber}
            canPrev={canPrev}
            hasMore={data.has_more}
            onPrev={prev}
            onNext={() => next(data.next_cursor)}
            loading={uploadsLoading}
          />
        </div>
      )}
    </div>
  );
}

// --- Deleted Records (what was removed, by whom, and why - the image
// itself is gone, but the transaction's data survives here) ---

interface DeletedFilters {
  transactionTypes: string[];
  search: string;
  startDate: string;
  endDate: string;
}
const EMPTY_DELETED_FILTERS: DeletedFilters = { transactionTypes: [], search: "", startDate: "", endDate: "" };

function DeletedUploadsTab({ brand }: { brand: Brand }) {
  const [branches, setBranches] = useState<string[]>([]);
  const [branch, setBranch] = useState("");
  const [branchesLoading, setBranchesLoading] = useState(true);
  const [types, setTypes] = useState<string[]>([]);
  const [draft, setDraft] = useState<DeletedFilters>(EMPTY_DELETED_FILTERS);
  const [applied, setApplied] = useState<DeletedFilters>(EMPTY_DELETED_FILTERS);
  const [filtersOpen, setFiltersOpen] = useState(true);
  const resetKey = `${branch}|${brand}|${applied.transactionTypes.join(",")}|${applied.search}|${applied.startDate}|${applied.endDate}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<DeletedUploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setBranchesLoading(true);
    listVisibleBranches(brand)
      .then((list) => {
        setBranches(list);
        setBranch((prev) => (list.includes(prev) ? prev : list[0] ?? ""));
      })
      .catch(() => setError("Could not load branches"))
      .finally(() => setBranchesLoading(false));
    setDraft(EMPTY_DELETED_FILTERS);
    setApplied(EMPTY_DELETED_FILTERS);
  }, [brand]);

  useEffect(() => {
    getVisibleTransactionTypes(brand)
      .then((res) => setTypes(res.types))
      .catch(() => {});
  }, [brand]);

  function fetchPage() {
    if (!branch) return;
    setError(null);
    setLoading(true);
    listDeletedUploads({
      branch,
      brand,
      transaction_type: applied.transactionTypes.length ? applied.transactionTypes.join(",") : undefined,
      search: applied.search || undefined,
      start_date: applied.startDate || undefined,
      end_date: applied.endDate || undefined,
      cursor,
      page_size: 10,
    })
      .then(setData)
      .catch(() => setError("Could not load deleted records"))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    fetchPage();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [branch, brand, applied, cursor]);

  function applyFilters() {
    setApplied(draft);
  }

  function resetFilters() {
    setDraft(EMPTY_DELETED_FILTERS);
    setApplied(EMPTY_DELETED_FILTERS);
  }

  const activeFilterChips: string[] = [];
  if (applied.transactionTypes.length) activeFilterChips.push(`Type: ${applied.transactionTypes.join(", ")}`);
  if (applied.search) activeFilterChips.push(`Search: "${applied.search}"`);
  if (applied.startDate) activeFilterChips.push(`Deleted From: ${applied.startDate}`);
  if (applied.endDate) activeFilterChips.push(`Deleted To: ${applied.endDate}`);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Deleted Records"
        description="Transactions whose upload was deleted - the image is gone, but its data is kept here for recordkeeping."
        actions={
          branchesLoading ? (
            <div className="flex items-center gap-2 text-slate-400 text-sm px-3 py-1.5">
              <Spinner size={16} />
              Loading branches...
            </div>
          ) : (
            <SearchableSelect value={branch} onChange={setBranch} options={branches} placeholder="Select branch" />
          )
        }
      />

      <Card padded={false}>
        <button
          onClick={() => setFiltersOpen((o) => !o)}
          className="w-full flex items-center justify-between px-4 py-3.5 bg-slate-900 text-white text-sm font-semibold"
        >
          <span className="flex items-center gap-2">
            <FilterIcon className="w-4 h-4" />
            Filters
          </span>
          <span className="text-xs font-normal text-slate-300">{filtersOpen ? "Hide" : "Show"}</span>
        </button>

        <div className="px-4 py-2.5 border-b border-slate-100 text-xs text-slate-500">
          {activeFilterChips.length === 0 ? (
            "No active filters"
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {activeFilterChips.map((chip) => (
                <span key={chip} className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
                  {chip}
                </span>
              ))}
            </div>
          )}
        </div>

        {filtersOpen && (
          <div className="p-4 space-y-4">
            <div>
              <p className="text-xs font-medium text-slate-500 mb-2">Search &amp; filter</p>
              <div className="flex flex-wrap gap-3">
                <Field label="Type" className="w-auto">
                  <MultiSelect
                    values={draft.transactionTypes}
                    onChange={(v) => setDraft({ ...draft, transactionTypes: v })}
                    options={types}
                    placeholder="All"
                  />
                </Field>
                <Field label="Search" className="flex-1 min-w-[12rem]">
                  <input
                    value={draft.search}
                    onChange={(e) => setDraft({ ...draft, search: e.target.value })}
                    placeholder="Filename or customer name..."
                    className={`${inputClass} py-1.5`}
                  />
                </Field>
              </div>
            </div>

            <div>
              <p className="text-xs font-medium text-slate-500 mb-2">Deletion date range</p>
              <div className="flex flex-wrap gap-3">
                <Field label="From" className="w-auto">
                  <input
                    type="date"
                    value={draft.startDate}
                    onChange={(e) => setDraft({ ...draft, startDate: e.target.value })}
                    className={`${inputClass} py-1.5`}
                  />
                </Field>
                <Field label="To" className="w-auto">
                  <input
                    type="date"
                    value={draft.endDate}
                    onChange={(e) => setDraft({ ...draft, endDate: e.target.value })}
                    className={`${inputClass} py-1.5`}
                  />
                </Field>
              </div>
            </div>

            <div className="flex gap-2 pt-1">
              <Button onClick={applyFilters}>Apply Filters</Button>
              <Button variant="secondary" onClick={resetFilters}>
                Reset Filters
              </Button>
            </div>
          </div>
        )}
      </Card>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {loading && !data && <UploadCardSkeleton thumbnailSize={0} metaCount={5} showBadge={false} />}
      {data && (
        <div className="space-y-3">
          {data.items.map((u) => (
            <div key={u.doc_id} className="bg-white rounded-2xl border border-slate-200/80 p-4 space-y-2">
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold text-slate-900 truncate">{u.filename}</p>
                <Badge tone={u.deletion_source === "delete_request" ? "amber" : "slate"}>
                  {u.deletion_source === "delete_request" ? "Via Delete Request" : "Direct Delete"}
                </Badge>
              </div>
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
                {u.palawan_reference && (
                  <span>
                    Lotes <span className="text-slate-700 font-medium">{u.palawan_reference}</span>
                  </span>
                )}
                <span>
                  Uploaded By <span className="text-slate-700 font-medium">{u.uploaded_by}</span>
                </span>
                <span>
                  Transaction Date <span className="text-slate-700 font-medium">{u.date}</span>
                </span>
              </div>
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500 pt-1.5 border-t border-slate-100">
                <span>
                  Deleted By{" "}
                  <span className="text-slate-700 font-medium">{u.deleted_by_display_name || u.deleted_by}</span>
                </span>
                <span>
                  Deleted At <span className="text-slate-700 font-medium">{formatManilaDateTime(u.deleted_at)}</span>
                </span>
                {u.deletion_reason && (
                  <span>
                    Reason <span className="text-slate-700 font-medium">{u.deletion_reason}</span>
                  </span>
                )}
              </div>
            </div>
          ))}
          {data.items.length === 0 && (
            <Card>
              <EmptyState icon={<TrashIcon className="w-5 h-5 text-slate-400" />} title="No deleted records found" />
            </Card>
          )}

          <CursorPagination
            page={pageNumber}
            canPrev={canPrev}
            hasMore={data.has_more}
            onPrev={prev}
            onNext={() => next(data.next_cursor)}
            loading={loading}
          />
        </div>
      )}
    </div>
  );
}

// --- Delete Requests ---

type DeleteRequestFilter = "pending" | "reviewed" | "approved" | "rejected" | "all";
type DecideMode = "review" | "decide";

function DeleteRequestsTab({ brand, onDecided }: { brand: Brand; onDecided: () => void }) {
  const { user } = useAuth();
  const canFinalizeDelete = user?.user_type === "supervisor" || user?.user_type === "super_admin";
  const [filter, setFilter] = useState<DeleteRequestFilter>("pending");
  const [types, setTypes] = useState<string[]>([]);
  const [transactionTypes, setTransactionTypes] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const resetKey = `${brand}|${filter}|${transactionTypes.join(",")}|${search}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<Awaited<ReturnType<typeof listDeleteRequests>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [deciding, setDeciding] = useState<DeleteRequest | null>(null);
  const [decideMode, setDecideMode] = useState<DecideMode>("review");
  const [decideApprove, setDecideApprove] = useState(true);
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  useEffect(() => {
    getVisibleTransactionTypes(brand)
      .then((res) => setTypes(res.types))
      .catch(() => {});
  }, [brand]);

  function fetchRequests() {
    setError(null);
    setData(null);
    listDeleteRequests({
      brand,
      status: filter,
      transaction_type: transactionTypes.length ? transactionTypes.join(",") : undefined,
      search: search || undefined,
      cursor,
      page_size: 10,
    })
      .then(setData)
      .catch(() => setError("Could not load delete requests"));
  }

  useEffect(() => {
    fetchRequests();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand, filter, transactionTypes, search, cursor]);

  function startDecide(request: DeleteRequest, mode: DecideMode, approve: boolean) {
    setDeciding(request);
    setDecideMode(mode);
    setDecideApprove(approve);
    setNote("");
  }

  async function confirmDecide() {
    if (!deciding) return;
    setSubmitting(true);
    try {
      if (decideMode === "review") {
        await reviewDeleteRequest(deciding.request_id, decideApprove, note.trim() || undefined);
      } else {
        await decideDeleteRequest(deciding.request_id, decideApprove, note.trim() || undefined);
      }
      setDeciding(null);
      fetchRequests();
      onDecided();
      setDialog({
        kind: "success",
        title:
          decideMode === "decide"
            ? decideApprove
              ? "Upload Deleted"
              : "Request Rejected"
            : decideApprove
            ? "Forwarded to Supervisor"
            : "Request Rejected",
        message:
          decideMode === "decide"
            ? decideApprove
              ? "The upload was removed and the branch has been informed."
              : "The branch's upload was kept."
            : decideApprove
            ? "This request now waits for a supervisor to finalize the deletion."
            : "The branch's upload was kept.",
      });
    } catch (err: any) {
      setDialog({
        kind: "error",
        title: "Action Failed",
        message: err?.response?.data?.detail || "Could not process this request.",
      });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}

      {deciding && (
        <Modal onClose={() => setDeciding(null)}>
          <div className="p-6 space-y-4">
            <div className="flex items-center gap-3">
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                  decideApprove ? "bg-red-100 text-red-600" : "bg-slate-100 text-slate-600"
                }`}
              >
                {decideApprove ? <TrashIcon className="w-5 h-5" /> : <AlertIcon className="w-5 h-5" />}
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {decideMode === "decide"
                    ? decideApprove
                      ? "Approve & Delete Upload"
                      : "Reject Delete Request"
                    : decideApprove
                    ? "Forward to Supervisor"
                    : "Reject Delete Request"}
                </h3>
                <p className="text-sm text-slate-600 mt-0.5">
                  {decideMode === "decide"
                    ? decideApprove
                      ? "This permanently deletes the upload. This cannot be undone."
                      : "The upload stays - the branch will see it was rejected."
                    : decideApprove
                    ? "Marks this reviewed and sends it to a supervisor to finalize the deletion."
                    : "The upload stays - the branch will see it was rejected."}
                </p>
              </div>
            </div>
            <Field label="Note to branch (optional)">
              <textarea
                value={note}
                onChange={(e) => setNote(e.target.value)}
                rows={2}
                maxLength={500}
                className={`${inputClass} resize-none`}
              />
            </Field>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => setDeciding(null)} className="flex-1 justify-center">
                Cancel
              </Button>
              <Button
                variant={decideApprove && decideMode === "decide" ? "danger" : "primary"}
                onClick={confirmDecide}
                loading={submitting}
                className="flex-1 justify-center"
              >
                {decideMode === "decide"
                  ? decideApprove
                    ? "Approve & Delete"
                    : "Reject"
                  : decideApprove
                  ? "Mark Reviewed"
                  : "Reject"}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      <PageHeader
        title="Delete Requests"
        description="Branch requests to delete a wrong upload - an admin reviews it, then a supervisor finalizes the deletion"
        actions={<Badge tone="red">{brand}</Badge>}
      />

      <Card className="flex flex-wrap gap-2 !py-3">
        {(["pending", "reviewed", "approved", "rejected", "all"] as DeleteRequestFilter[]).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors capitalize ${
              filter === f ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            }`}
          >
            {f}
          </button>
        ))}
      </Card>

      <Card className="flex flex-wrap gap-3 !py-3">
        <Field label="Type" className="w-auto">
          <MultiSelect
            values={transactionTypes}
            onChange={setTransactionTypes}
            options={types}
            placeholder="All"
          />
        </Field>
        <Field label="Search" className="flex-1 min-w-[12rem]">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filename or customer name..."
            className={`${inputClass} py-1.5`}
          />
        </Field>
      </Card>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {!data && !error && <UploadCardSkeleton thumbnailSize={64} metaCount={4} />}

      {data && (
        <div className="space-y-3">
          {data.items.map((r) => (
            <div
              key={r.request_id}
              className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04)] p-4 flex items-center gap-4"
            >
              <LazyThumbnail src={r.image_url} alt={r.filename} size={64} />

              <div className="flex-1 min-w-0 space-y-2">
                <div className="flex items-center gap-2">
                  <p className="font-semibold text-slate-900 truncate">{r.filename}</p>
                  {r.status === "pending" && <Badge tone="amber">Pending Review</Badge>}
                  {r.status === "reviewed" && <Badge tone="blue">Awaiting Supervisor</Badge>}
                  {r.status === "approved" && <Badge tone="red">Deleted</Badge>}
                  {r.status === "rejected" && <Badge tone="slate">Rejected</Badge>}
                </div>
                <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500">
                  <span>
                    Branch <span className="text-slate-700 font-medium">{r.branch}</span>
                  </span>
                  <span className="flex items-center gap-1.5">
                    Type <span className="text-slate-700 font-medium">{r.transaction_type}</span>
                    {isKyc(r.transaction_type) && r.risk_level && <RiskBadge level={r.risk_level} />}
                  </span>
                  {isKyc(r.transaction_type) && r.customer_name && (
                    <span>
                      Customer <span className="text-slate-700 font-medium">{r.customer_name}</span>
                    </span>
                  )}
                  <span>
                    Transaction Date <span className="text-slate-700 font-medium">{r.upload_date}</span>
                  </span>
                  <span>
                    Uploaded By <span className="text-slate-700 font-medium">{r.uploaded_by}</span>
                  </span>
                  <span>
                    Requested By <span className="text-slate-700 font-medium">{r.requested_by}</span>
                  </span>
                  <span>
                    Requested <span className="text-slate-700 font-medium">{formatManilaDateTime(r.requested_at)}</span>
                  </span>
                </div>
                {isKyc(r.transaction_type) && (r.compliance_tags ?? []).length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(r.compliance_tags ?? []).map((tag) => (
                      <span
                        key={tag}
                        className="inline-flex items-center text-xs font-semibold px-2.5 py-1 rounded-full bg-red-600 text-white"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
                <p className="text-sm text-slate-600 bg-slate-50 rounded-lg px-3 py-2">
                  <span className="font-medium text-slate-700">Reason: </span>
                  {r.reason}
                </p>
                {r.review_note && (
                  <p className="text-xs text-slate-500">
                    <span className="font-medium">Admin note: </span>
                    {r.review_note}
                  </p>
                )}
                {(r.status === "approved" || r.status === "rejected") &&
                  r.decision_note &&
                  r.decision_note !== r.review_note && (
                    <p className="text-xs text-slate-500">
                      <span className="font-medium">Supervisor note: </span>
                      {r.decision_note}
                    </p>
                  )}
              </div>

              {r.status === "pending" && (
                <div className="flex flex-col gap-2 shrink-0">
                  <Button variant="primary" size="sm" onClick={() => startDecide(r, "review", true)}>
                    Mark Reviewed
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => startDecide(r, "review", false)}>
                    Reject
                  </Button>
                </div>
              )}

              {r.status === "reviewed" && canFinalizeDelete && (
                <div className="flex flex-col gap-2 shrink-0">
                  <Button variant="danger" size="sm" onClick={() => startDecide(r, "decide", true)}>
                    Approve &amp; Delete
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => startDecide(r, "decide", false)}>
                    Reject
                  </Button>
                </div>
              )}

              {r.status === "reviewed" && !canFinalizeDelete && (
                <div className="shrink-0 text-xs text-slate-400 max-w-[9rem] text-right">
                  Waiting for a supervisor to finalize the deletion
                </div>
              )}
            </div>
          ))}

          {data.items.length === 0 && (
            <Card>
              <EmptyState icon={<TrashIcon className="w-5 h-5 text-slate-400" />} title="No delete requests found" />
            </Card>
          )}

          <CursorPagination
            page={pageNumber}
            canPrev={canPrev}
            hasMore={data.has_more}
            loading={!data}
            onPrev={prev}
            onNext={() => next(data.next_cursor)}
          />
        </div>
      )}
    </div>
  );
}

// --- Branch Accounts ---

const ACCOUNTS_PAGE_SIZE = 20;

function AccountsTab() {
  const [accounts, setAccounts] = useState<BranchAccount[] | null>(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<BranchAccount | null>(null);
  const [deleting, setDeleting] = useState<BranchAccount | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [closedBranches, setClosedBranches] = useState<Set<string> | null>(null);
  const [closingBranch, setClosingBranch] = useState<BranchAccount | null>(null);
  const [togglingClosed, setTogglingClosed] = useState<string | null>(null);
  const [unregisteredBranches, setUnregisteredBranches] = useState<Set<string> | null>(null);
  const [togglingRegistered, setTogglingRegistered] = useState<string | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  function reload() {
    listBranchAccounts()
      .then(setAccounts)
      .catch(() => setError("Could not load branch accounts"));
  }

  function reloadClosed() {
    listClosedBranches()
      .then((list) => setClosedBranches(new Set(list)))
      .catch(() => {});
  }

  function reloadUnregistered() {
    listUnregisteredBranches()
      .then((list) => setUnregisteredBranches(new Set(list)))
      .catch(() => {});
  }

  useEffect(reload, []);
  useEffect(reloadClosed, []);
  useEffect(reloadUnregistered, []);

  useEffect(() => {
    setPage(1);
  }, [search]);

  const visibleAccounts = (accounts ?? []).filter((a) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      a.branch.toLowerCase().includes(q) ||
      a.username.toLowerCase().includes(q) ||
      a.corporations.toLowerCase().includes(q)
    );
  });

  const totalPages = Math.max(1, Math.ceil(visibleAccounts.length / ACCOUNTS_PAGE_SIZE));
  const pagedAccounts = visibleAccounts.slice((page - 1) * ACCOUNTS_PAGE_SIZE, page * ACCOUNTS_PAGE_SIZE);

  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteBranchAccount(deleting.doc_id);
      setDeleting(null);
      reload();
      setDialog({ kind: "success", title: "Deleted", message: `Removed account '${deleting.username}'.` });
    } catch {
      setDeleting(null);
      setDialog({ kind: "error", title: "Delete Failed", message: "Could not delete this branch account." });
    }
  }

  async function toggleDisabled(a: BranchAccount) {
    setTogglingId(a.doc_id);
    try {
      await updateBranchAccount(a.doc_id, { disabled: !a.disabled });
      reload();
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not change this account's status." });
    } finally {
      setTogglingId(null);
    }
  }

  async function confirmCloseBranch() {
    if (!closingBranch) return;
    setTogglingClosed(closingBranch.branch);
    try {
      await setBranchClosed(closingBranch.branch, true);
      setClosingBranch(null);
      reloadClosed();
    } catch {
      setDialog({ kind: "error", title: "Could Not Close Branch", message: "Please try again." });
    } finally {
      setTogglingClosed(null);
    }
  }

  async function reopenBranch(branch: string) {
    setTogglingClosed(branch);
    try {
      await setBranchClosed(branch, false);
      reloadClosed();
    } catch {
      setDialog({ kind: "error", title: "Could Not Reopen Branch", message: "Please try again." });
    } finally {
      setTogglingClosed(null);
    }
  }

  async function toggleRegistered(branch: string, nextRegistered: boolean) {
    setTogglingRegistered(branch);
    try {
      await setBranchRegistered(branch, nextRegistered);
      reloadUnregistered();
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not change this branch's BSP registration tag." });
    } finally {
      setTogglingRegistered(null);
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {deleting && (
        <ConfirmDialog
          title="Delete Branch Account"
          message={`Permanently remove the login for '${deleting.username}' (${deleting.branch})? This cannot be undone - to keep the record but block login, use Disable instead.`}
          onConfirm={handleDelete}
          onCancel={() => setDeleting(null)}
        />
      )}
      {closingBranch && (
        <ConfirmDialog
          title="Close Branch"
          message={`Mark "${closingBranch.branch}" as closed? It stops showing up in Branch Activity Monitor (and its "no upload" alerts). Its past uploads stay viewable in Uploads, and this login keeps working - closing is just a reporting tag, not the same as Disable.`}
          confirmLabel="Close Branch"
          onConfirm={confirmCloseBranch}
          onCancel={() => setClosingBranch(null)}
        />
      )}
      {formOpen && (
        <BranchAccountFormModal
          account={editing}
          onClose={() => {
            setFormOpen(false);
            setEditing(null);
          }}
          onSaved={() => {
            setFormOpen(false);
            setEditing(null);
            reload();
          }}
        />
      )}

      <PageHeader
        title="Branch Accounts"
        description="Create branch logins, disable access, or close a branch out of Branch Activity reporting"
        actions={
          <Button
            icon={<PlusIcon className="w-4 h-4" />}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            New Branch Account
          </Button>
        }
      />

      <div className="relative">
        <SearchIcon className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search branch, username or corporation..."
          className={`${inputClass} pl-10`}
        />
      </div>

      <Card>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(accounts || !error) && (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-200">
                <th className="py-2 font-semibold">Branch</th>
                <th className="py-2 font-semibold">Corporation</th>
                <th className="py-2 font-semibold">Username</th>
                <th className="py-2 font-semibold">Status</th>
                <th className="py-2"></th>
              </tr>
            </thead>
            <tbody>
              {!accounts && <TableSkeleton columns={5} />}
              {pagedAccounts.map((a) => (
                <tr key={a.doc_id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60 transition-colors">
                  <td className="py-2.5 text-slate-900 font-medium">{a.branch}</td>
                  <td className="py-2.5 text-slate-600">{a.corporations}</td>
                  <td className="py-2.5 text-slate-600">{a.username}</td>
                  <td className="py-2.5 space-x-1.5">
                    <Badge tone={a.disabled ? "red" : "green"}>{a.disabled ? "Disabled" : "Active"}</Badge>
                    {closedBranches?.has(a.branch) && <Badge tone="slate">Closed</Badge>}
                    {unregisteredBranches?.has(a.branch) && <Badge tone="amber">Not Registered</Badge>}
                  </td>
                  <td className="py-2.5 text-right">
                    <ActionMenu
                      items={[
                        {
                          label: a.disabled ? "Enable" : "Disable",
                          onClick: () => toggleDisabled(a),
                          disabled: togglingId === a.doc_id,
                        },
                        closedBranches?.has(a.branch)
                          ? {
                              label: "Reopen",
                              onClick: () => reopenBranch(a.branch),
                              disabled: togglingClosed === a.branch,
                            }
                          : {
                              label: "Close",
                              onClick: () => setClosingBranch(a),
                              disabled: togglingClosed === a.branch,
                            },
                        {
                          label: unregisteredBranches?.has(a.branch) ? "Mark Registered" : "Mark Not Registered",
                          onClick: () => toggleRegistered(a.branch, !!unregisteredBranches?.has(a.branch)),
                          disabled: togglingRegistered === a.branch,
                        },
                        {
                          label: "Edit",
                          onClick: () => {
                            setEditing(a);
                            setFormOpen(true);
                          },
                        },
                        {
                          label: "Delete",
                          onClick: () => setDeleting(a),
                          tone: "danger",
                        },
                      ]}
                    />
                  </td>
                </tr>
              ))}
              {accounts && visibleAccounts.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-4 text-center text-slate-400">
                    {accounts.length === 0 ? "No branch accounts yet" : "No accounts match your search"}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        )}

        {accounts && visibleAccounts.length > 0 && (
          <Pagination
            page={page}
            totalPages={totalPages}
            onChange={setPage}
            summary={`Showing ${(page - 1) * ACCOUNTS_PAGE_SIZE + 1}–${Math.min(
              page * ACCOUNTS_PAGE_SIZE,
              visibleAccounts.length
            )} of ${visibleAccounts.length}`}
          />
        )}
      </Card>
    </div>
  );
}

function BranchAccountFormModal({
  account,
  onClose,
  onSaved,
}: {
  account: BranchAccount | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const isEdit = !!account;
  const [branch, setBranch] = useState(account?.branch ?? "");
  const [corporation, setCorporation] = useState(account?.corporations ?? "");
  const [username, setUsername] = useState(account?.username ?? "");
  const [password, setPassword] = useState("");
  const [corporations, setCorporations] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listScopedCorporations()
      .then(setCorporations)
      .catch(() => {});
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!branch.trim() || !corporation.trim() || !username.trim()) {
      setError("Branch, corporation and username are all required.");
      return;
    }
    if (!isEdit && !password.trim()) {
      setError("Password is required for a new account.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      if (isEdit) {
        await updateBranchAccount(account!.doc_id, {
          branch: branch.trim(),
          corporations: corporation.trim(),
          username: username.trim(),
          ...(password.trim() ? { password: password.trim() } : {}),
        });
      } else {
        await createBranchAccount({
          branch: branch.trim(),
          corporations: corporation.trim(),
          username: username.trim(),
          password: password.trim(),
        });
      }
      onSaved();
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Could not save this branch account.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal onClose={onClose}>
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        <h3 className="text-base font-bold text-slate-900">{isEdit ? "Edit Branch Account" : "New Branch Account"}</h3>
        {error && <p className="text-sm text-red-600">{error}</p>}

        <Field label="Branch Name">
          <input
            value={branch}
            onChange={(e) => setBranch(e.target.value)}
            placeholder="e.g. Zapote Joyas"
            className={inputClass}
          />
        </Field>
        <Field label="Corporation">
          <input
            list="scoped-corporations"
            value={corporation}
            onChange={(e) => setCorporation(e.target.value)}
            placeholder="Select or type a corporation"
            className={inputClass}
          />
          <datalist id="scoped-corporations">
            {corporations.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </Field>
        <Field label="Username">
          <input value={username} onChange={(e) => setUsername(e.target.value)} className={inputClass} />
        </Field>
        <Field label="Password" hint={isEdit && <span className="text-slate-400 font-normal">(leave blank to keep current)</span>}>
          <PasswordInput value={password} onChange={setPassword} autoComplete="new-password" />
        </Field>

        <div className="flex gap-2 pt-2">
          <Button type="submit" loading={saving} className="flex-1 justify-center">
            {saving ? "Saving..." : "Save"}
          </Button>
          <Button type="button" variant="secondary" onClick={onClose} className="flex-1 justify-center">
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function AuditTab({ brand }: { brand: Brand }) {
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const resetKey = `${brand}|${action}|${actor}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<AuditPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setError(null);
    setLoading(true);
    getAuditLog({ brand, action: action || undefined, actor: actor || undefined, cursor, page_size: 20 })
      .then(setData)
      .catch(() => setError("Could not load audit trail"))
      .finally(() => setLoading(false));
  }, [brand, action, actor, cursor]);

  return (
    <div className="space-y-5">
      <PageHeader title="Audit Trail" actions={<Badge tone="red">{brand}</Badge>} />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Event">
          <select
            value={action}
            onChange={(e) => setAction(e.target.value)}
            className={`${inputClass} py-1.5 min-w-[12rem]`}
          >
            <option value="">All Events</option>
            {AUDIT_ACTIONS.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Actor" className="flex-1 min-w-[12rem]">
          <input
            value={actor}
            onChange={(e) => setActor(e.target.value)}
            placeholder="Filter by username..."
            className={`${inputClass} py-1.5`}
          />
        </Field>
      </Card>

      <Card>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-3">
          {data?.total_count != null ? `${data.total_count} event(s)` : "Events"}
        </h3>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(data || !error) && (
          <>
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 font-semibold">Time</th>
                  <th className="py-2 font-semibold">Actor</th>
                  <th className="py-2 font-semibold">Action</th>
                  <th className="py-2 font-semibold">Details</th>
                </tr>
              </thead>
              <tbody>
                {!data && <TableSkeleton columns={4} />}
                {data?.items.map((e) => (
                  <tr key={e.doc_id} className="border-b border-slate-100 last:border-0 align-top hover:bg-slate-50/60 transition-colors">
                    <td className="py-2.5 text-slate-500 whitespace-nowrap">
                      {formatManilaDateTime(e.timestamp)}
                    </td>
                    <td className="py-2.5 text-slate-900 font-medium whitespace-nowrap">
                      {e.actor_display_name ?? e.actor}
                      {e.actor_display_name && <div className="text-[11px] text-slate-400 font-normal">{e.actor}</div>}
                    </td>
                    <td className="py-2.5 text-slate-600 whitespace-nowrap">{e.action}</td>
                    <td className="py-2.5 text-slate-500 max-w-xs break-words">
                      {Object.entries(e.details || {})
                        .map(([k, v]) => `${k}: ${v}`)
                        .join(", ")}
                    </td>
                  </tr>
                ))}
                {data?.items.length === 0 && (
                  <tr>
                    <td colSpan={4} className="py-4 text-center text-slate-400">
                      No audit entries found
                    </td>
                  </tr>
                )}
              </tbody>
            </table>

            {data && (
              <CursorPagination
                page={pageNumber}
                canPrev={canPrev}
                hasMore={data.has_more}
                loading={loading}
                onPrev={prev}
                onNext={() => next(data.next_cursor)}
              />
            )}
          </>
        )}
      </Card>
    </div>
  );
}

// --- Head Office Uploads (Brand A only - Head Office has no Brand A/B
// concept of its own, same reasoning as Memos being Brand A-only) ---

function HeadOfficeUploadsTab({ brand }: { brand: Brand }) {
  const [departments, setDepartments] = useState<string[]>([]);
  const [departmentConfig, setDepartmentConfig] = useState<HeadOfficeDepartmentConfig>({});
  const [department, setDepartment] = useState("");
  const [transactionType, setTransactionType] = useState("");
  const [search, setSearch] = useState("");
  const resetKey = `${brand}|${department}|${transactionType}|${search}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<Awaited<ReturnType<typeof listHeadOfficeUploads>> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const transactionTypes = department
    ? departmentConfig[department]?.transactions ?? []
    : Array.from(new Set(Object.values(departmentConfig).flatMap((c) => c.transactions))).sort();

  useEffect(() => {
    listHeadOfficeDepartments()
      .then(setDepartments)
      .catch(() => {});
    listHeadOfficeDepartmentConfig()
      .then(setDepartmentConfig)
      .catch(() => {});
  }, []);

  // Department changed: the transaction-type dropdown's options cascade off
  // it, so clear any selection that's no longer valid for the new department.
  useEffect(() => {
    setTransactionType("");
  }, [department]);

  useEffect(() => {
    setError(null);
    setLoading(true);
    listHeadOfficeUploads({
      department: department || undefined,
      transaction_type: transactionType || undefined,
      brand,
      search: search || undefined,
      cursor,
      page_size: 10,
    })
      .then(setData)
      .catch(() => setError("Could not load Head Office uploads"))
      .finally(() => setLoading(false));
  }, [brand, department, transactionType, search, cursor]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Head Office"
        description="Documents filed by Head Office departments"
        actions={<Badge tone="red">{brand}</Badge>}
      />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Department">
          <select
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            className={`${inputClass} py-1.5 min-w-[14rem]`}
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Transaction Type">
          <select
            value={transactionType}
            onChange={(e) => setTransactionType(e.target.value)}
            className={`${inputClass} py-1.5 min-w-[14rem]`}
          >
            <option value="">All Types</option>
            {transactionTypes.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </Field>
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
              <div className="flex-1 min-w-0 space-y-2">
                <p className="font-semibold text-slate-900 truncate">{u.filename}</p>
                <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500">
                  <span>
                    Department <span className="text-slate-700 font-medium">{u.department}</span>
                  </span>
                  <span>
                    Corporation <span className="text-slate-700 font-medium">{u.corporation}</span>
                  </span>
                  <span>
                    Uploaded By <span className="text-slate-700 font-medium">{u.uploaded_by}</span>
                  </span>
                  <span>
                    Date <span className="text-slate-700 font-medium">{formatManilaDateTime(u.timestamp)}</span>
                  </span>
                </div>
                <span className={`inline-block text-xs font-medium px-2 py-0.5 rounded-full ${TYPE_TAG_CLASS}`}>
                  {u.transaction_type}
                </span>
              </div>
            </div>
          ))}

          {data.items.length === 0 && (
            <Card>
              <EmptyState
                icon={<BuildingIcon className="w-5 h-5 text-slate-400" />}
                title="No Head Office uploads found"
              />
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

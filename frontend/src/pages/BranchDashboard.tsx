import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { useTabParam } from "../lib/useTabParam";
import { manilaTodayIso } from "../lib/date";
import { useCursorPagination } from "../lib/cursorPagination";
import { ActionMenu } from "../components/ActionMenu";
import { BrandToggle } from "../components/BrandToggle";
import { DailyReportCard } from "../components/DailyReportCard";
import { Dialog } from "../components/Dialog";
import { FileDropZone } from "../components/FileDropZone";
import { AboutUsButton } from "../components/AboutUsButton";
import { ItTicketDeskButton } from "../components/ItTicketDeskButton";
import { MemosPanel } from "../components/MemosPanel";
import { ReconciliationBanner } from "../components/ReconciliationBanner";
import { RiskBadge } from "../components/RiskBadge";
import { Spinner } from "../components/Spinner";
import { Sidebar, type SidebarNavItem } from "../components/Sidebar";
import {
  Button,
  Card,
  CursorPagination,
  Field,
  Modal,
  PageHeader,
  Badge,
  EmptyState,
  TableSkeleton,
  inputClass,
} from "../components/ui";
import { DocumentsIcon, MemoIcon, UploadCloudIcon } from "../components/icons";
import {
  checkDuplicateCustomer,
  createDeleteRequest,
  createUpload,
  getUnreadMemoCount,
  getVisibleTransactionTypes,
  listMyDeleteRequests,
  listUploads,
  markMemosRead,
  RISK_LEVEL_OPTIONS,
  type Brand,
  type DeleteRequest,
  type DuplicateCustomerMatch,
  type RiskLevel,
  type UploadRecord,
  type UploadsPage,
  type VisibleType,
} from "../lib/api";

const MAX_FILE_SIZE = 50 * 1024 * 1024;
type Tab = "upload" | "uploads" | "memos";

const RISK_SELECTED_CLASSES: Record<RiskLevel, string> = {
  low: "border-green-500 bg-green-50 text-green-700",
  medium: "border-amber-500 bg-amber-50 text-amber-700",
  high: "border-red-500 bg-red-50 text-red-700",
};

export function BranchDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useTabParam<Tab>("upload");
  const [brand, setBrand] = useState<Brand>("Brand A");
  const [unreadMemos, setUnreadMemos] = useState(0);

  useEffect(() => {
    getUnreadMemoCount(brand).then(setUnreadMemos).catch(() => {});
  }, [brand]);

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
  ];

  return (
    <div className="h-screen bg-slate-50 flex overflow-hidden">
      <Sidebar
        roleLabel="Branch"
        subtitle={
          <>
            {user?.branch} &middot; {user?.corporations}
          </>
        }
        footerExtra={
          <>
            <ItTicketDeskButton />
            <AboutUsButton />
          </>
        }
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
        <div className={`${tab === "uploads" ? "max-w-6xl" : "max-w-3xl"} mx-auto space-y-5`}>
          {tab === "upload" && <UploadTab brand={brand} />}
          {tab === "uploads" && <MyUploadsTab brand={brand} />}
          {tab === "memos" && <MemosTab brand={brand} />}
        </div>
      </main>
    </div>
  );
}

function UploadTab({ brand }: { brand: Brand }) {
  const { user } = useAuth();
  const [types, setTypes] = useState<VisibleType[]>([]);
  const [typesLoading, setTypesLoading] = useState(true);
  const [transactionType, setTransactionType] = useState("");
  const [customerTransactionType, setCustomerTransactionType] = useState("");
  const [lotes, setLotes] = useState("");
  const [firstName, setFirstName] = useState("");
  const [middleName, setMiddleName] = useState("");
  const [lastName, setLastName] = useState("");
  const [riskLevel, setRiskLevel] = useState<RiskLevel | "">("");
  const [date, setDate] = useState(manilaTodayIso);
  const [uploadedBy, setUploadedBy] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );
  const [duplicateMatches, setDuplicateMatches] = useState<DuplicateCustomerMatch[]>([]);
  const [duplicateChecking, setDuplicateChecking] = useState(false);
  const [duplicateAcknowledged, setDuplicateAcknowledged] = useState(false);

  useEffect(() => {
    setLoadError(null);
    setTypesLoading(true);
    getVisibleTransactionTypes(brand)
      .then((res) => {
        const detailed =
          res.types_detailed ?? res.types.map((name) => ({ name, lotes_required: true }));
        setTypes(detailed);
        setTransactionType(detailed.length > 0 ? detailed[0].name : "");
      })
      .catch(() => setLoadError("Could not load transaction types"))
      .finally(() => setTypesLoading(false));
  }, [brand]);

  const requiresLotes = useMemo(
    () => (types ?? []).find((t) => t.name === transactionType)?.lotes_required ?? false,
    [types, transactionType]
  );
  // KYC Individual/Corporate Records are a fixed pair built into the app
  // (not a per-type Super Admin setting) - any transaction type named
  // "KYC ..." gets the customer-name + risk-tag + duplicate-check UI
  // automatically, so adding e.g. a future "KYC Business Records" type
  // just works without any extra configuration step.
  const requiresCustomerName = useMemo(() => transactionType.trim().toUpperCase().startsWith("KYC"), [
    transactionType,
  ]);

  // What actual transaction (e.g. "Jewelry New", "Palawan Sendout") the KYC
  // record is being filed for - picked from the same brand's regular
  // transaction types, excluding the KYC entries themselves and the
  // "Utilities - ..." bill-payment types (Electric/Water/Internet) - not a
  // transaction a KYC record would ever be filed against.
  const customerTransactionTypeOptions = useMemo(
    () =>
      types.filter(
        (t) => !t.name.trim().toUpperCase().startsWith("KYC") && !t.name.trim().toUpperCase().startsWith("UTILITIES")
      ),
    [types]
  );

  useEffect(() => {
    if (!requiresCustomerName) {
      setCustomerTransactionType("");
      return;
    }
    if (!customerTransactionTypeOptions.some((t) => t.name === customerTransactionType)) {
      setCustomerTransactionType(customerTransactionTypeOptions[0]?.name ?? "");
    }
  }, [requiresCustomerName, customerTransactionTypeOptions, customerTransactionType]);

  // Changing the name (or switching type) invalidates whatever duplicate
  // result/acknowledgement applied to the previous name - re-check before
  // letting a new name through unchecked. Middle name deliberately isn't
  // part of the trigger/query - matching is first+last only (see the
  // backend endpoint's docstring), so a middle-name edit alone shouldn't
  // re-run the check or change the result.
  useEffect(() => {
    setDuplicateMatches([]);
    setDuplicateAcknowledged(false);
    if (!requiresCustomerName || firstName.trim().length < 2 || lastName.trim().length < 2) {
      setDuplicateChecking(false);
      return;
    }
    setDuplicateChecking(true);
    const handle = setTimeout(() => {
      checkDuplicateCustomer({
        branch: user?.branch ?? "",
        transaction_type: transactionType,
        first_name: firstName.trim(),
        last_name: lastName.trim(),
      })
        .then(setDuplicateMatches)
        .catch(() => setDuplicateMatches([]))
        .finally(() => setDuplicateChecking(false));
    }, 500);
    return () => clearTimeout(handle);
  }, [requiresCustomerName, firstName, lastName, transactionType, user?.branch]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (!uploadedBy.trim()) {
      setDialog({ kind: "error", title: "Missing Name", message: "Please enter your name before uploading." });
      return;
    }
    if (!transactionType) {
      setDialog({
        kind: "error",
        title: "No Transaction Type",
        message: "No transaction type is available for this brand.",
      });
      return;
    }
    if (files.length === 0) {
      setDialog({
        kind: "error",
        title: "No Files Selected",
        message: "Please choose at least one file to upload.",
      });
      return;
    }
    if (requiresCustomerName && (!firstName.trim() || !lastName.trim())) {
      setDialog({
        kind: "error",
        title: "Missing Customer Name",
        message: "Please enter the customer's first and last name.",
      });
      return;
    }
    if (requiresCustomerName && !riskLevel) {
      setDialog({ kind: "error", title: "Missing Risk Level", message: "Please tag this customer's risk level." });
      return;
    }
    if (requiresCustomerName && !customerTransactionType) {
      setDialog({
        kind: "error",
        title: "Missing Transaction Type",
        message: "Please choose what transaction this customer's record is for.",
      });
      return;
    }
    if (requiresCustomerName && duplicateMatches.length > 0 && !duplicateAcknowledged) {
      setDialog({
        kind: "error",
        title: "Duplicate Customer",
        message: "This customer already has a record. Review it below, then confirm you still want to continue.",
      });
      return;
    }

    setProgress({ done: 0, total: files.length });
    try {
      for (let i = 0; i < files.length; i++) {
        await createUpload({
          file: files[i],
          branch: user?.branch ?? "",
          corporation: user?.corporations ?? "",
          transaction_type: transactionType,
          date,
          uploaded_by: uploadedBy.trim(),
          brand,
          palawan_reference: requiresLotes ? lotes.trim() || undefined : undefined,
          customer_first_name: requiresCustomerName ? firstName.trim() || undefined : undefined,
          customer_middle_name: requiresCustomerName ? middleName.trim() || undefined : undefined,
          customer_last_name: requiresCustomerName ? lastName.trim() || undefined : undefined,
          risk_level: requiresCustomerName ? riskLevel || undefined : undefined,
          customer_transaction_type: requiresCustomerName ? customerTransactionType || undefined : undefined,
        });
        setProgress({ done: i + 1, total: files.length });
      }
      setDialog({
        kind: "success",
        title: "Upload Successful",
        message: `Uploaded ${files.length} file(s) to ${brand} successfully.`,
      });
      setFiles([]);
      setLotes("");
      setFirstName("");
      setMiddleName("");
      setLastName("");
      setRiskLevel("");
      setDuplicateMatches([]);
      setDuplicateAcknowledged(false);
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
    <div className="space-y-5">
      <ReconciliationBanner branch={user?.branch ?? ""} brand={brand} date={date} />

      <Card className="p-0 overflow-hidden">
      <form onSubmit={handleSubmit} className="p-6 space-y-5">
        {dialog && (
          <Dialog
            kind={dialog.kind}
            title={dialog.title}
            message={dialog.message}
            onClose={() => setDialog(null)}
          />
        )}

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-red-50 text-red-600 flex items-center justify-center shrink-0">
              <UploadCloudIcon />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Upload Transaction Image</h2>
              <p className="text-xs text-slate-400">Attach one or more files for this transaction</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {typesLoading && <Spinner size={14} className="text-slate-400" />}
            <Badge tone="red">{brand}</Badge>
          </div>
        </div>

        {loadError && <p className="text-sm text-red-600">{loadError}</p>}

        <Field label="Transaction Type">
          <select
            value={transactionType}
            onChange={(e) => setTransactionType(e.target.value)}
            disabled={typesLoading}
            className={`${inputClass} disabled:opacity-50`}
          >
            {types.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name}
              </option>
            ))}
          </select>
        </Field>

        {requiresLotes && (
          <Field label="Lotes">
            <input
              type="text"
              inputMode="numeric"
              value={lotes}
              onChange={(e) => setLotes(e.target.value.replace(/\D/g, ""))}
              placeholder="Enter lotes"
              className={inputClass}
            />
          </Field>
        )}

        {requiresCustomerName && (
          <div className="space-y-4">
            <div className="flex flex-col sm:flex-row gap-4">
              <Field label="First Name" hint={<span className="text-red-500">*</span>} className="flex-1">
                <input
                  type="text"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  placeholder="First name"
                  required
                  className={inputClass}
                />
              </Field>
              <Field label="Middle Name" className="flex-1">
                <input
                  type="text"
                  value={middleName}
                  onChange={(e) => setMiddleName(e.target.value)}
                  placeholder="Middle name (optional)"
                  className={inputClass}
                />
              </Field>
              <Field label="Last Name" hint={<span className="text-red-500">*</span>} className="flex-1">
                <input
                  type="text"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  placeholder="Last name"
                  required
                  className={inputClass}
                />
              </Field>
            </div>
            {duplicateChecking && (
              <p className="text-xs text-slate-400 mt-1.5 flex items-center gap-1.5">
                <Spinner size={12} />
                Checking for an existing record...
              </p>
            )}
            {!duplicateChecking && duplicateMatches.length > 0 && (
              <div className="mt-2.5 bg-amber-50 border border-amber-200 rounded-xl p-3.5 space-y-3">
                <p className="text-sm font-semibold text-amber-800">
                  This customer already has a record for "{transactionType}" at this branch
                </p>
                <div className="space-y-2">
                  {duplicateMatches.map((m) => (
                    <div key={m.doc_id} className="flex items-center gap-3 bg-white rounded-lg border border-amber-200/80 p-2">
                      <a href={m.image_url} target="_blank" rel="noreferrer" className="shrink-0">
                        <img
                          src={m.image_url}
                          alt={m.filename}
                          className="w-14 h-14 rounded-md object-cover border border-slate-200"
                        />
                      </a>
                      <div className="min-w-0 text-xs text-slate-600">
                        <p className="font-medium text-slate-900 truncate flex items-center gap-1.5">
                          {m.customer_name || m.filename}
                          {m.risk_level && <RiskBadge level={m.risk_level} />}
                        </p>
                        <p className="truncate">{m.filename}</p>
                        <p>
                          Uploaded by <span className="font-medium">{m.uploaded_by}</span> on {m.date}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
                <label className="flex items-center gap-2 text-sm text-amber-800 select-none cursor-pointer pt-1 border-t border-amber-200">
                  <input
                    type="checkbox"
                    checked={duplicateAcknowledged}
                    onChange={(e) => setDuplicateAcknowledged(e.target.checked)}
                    className="w-4 h-4 accent-amber-600 mt-1"
                  />
                  <span className="pt-1">I've reviewed this and still want to upload</span>
                </label>
              </div>
            )}
          </div>
        )}

        {requiresCustomerName && (
          <Field label="Transaction Type of Customer" hint={<span className="text-red-500">*</span>}>
            <select
              value={customerTransactionType}
              onChange={(e) => setCustomerTransactionType(e.target.value)}
              disabled={typesLoading}
              className={`${inputClass} disabled:opacity-50`}
            >
              {customerTransactionTypeOptions.map((t) => (
                <option key={t.name} value={t.name}>
                  {t.name}
                </option>
              ))}
            </select>
          </Field>
        )}

        {requiresCustomerName && (
          <Field label="Risk Level" hint={<span className="text-red-500">*</span>}>
            <div className="flex gap-2">
              {RISK_LEVEL_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setRiskLevel(opt.value)}
                  className={`flex-1 text-sm font-semibold rounded-xl py-2.5 border-2 transition-colors ${
                    riskLevel === opt.value
                      ? RISK_SELECTED_CLASSES[opt.value]
                      : "border-slate-200 text-slate-500 hover:bg-slate-50"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </Field>
        )}

        <Field label="Date">
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className={inputClass} />
        </Field>

        <Field label="Your Name">
          <input
            type="text"
            value={uploadedBy}
            onChange={(e) => setUploadedBy(e.target.value)}
            placeholder="Enter your name"
            className={inputClass}
          />
        </Field>

        <Field label="Files">
          <FileDropZone
            files={files}
            onChange={setFiles}
            maxFileSize={MAX_FILE_SIZE}
            accept="image/*,.jfif,.heic,.heif,.bmp,.tif,.tiff,.jpg,.jpeg,.png,.gif,.webp,.avif"
          />
        </Field>

        {progress && (
          <div className="flex items-center gap-2 text-sm text-slate-600 bg-slate-50 rounded-xl px-3.5 py-2.5">
            <Spinner size={16} className="text-red-500" />
            Uploading {progress.done}/{progress.total}...
          </div>
        )}

        <Button type="submit" disabled={!!progress} icon={<UploadCloudIcon className="w-4 h-4" />}>
          {progress ? "Uploading..." : `Upload to ${brand}`}
        </Button>
      </form>
      </Card>
    </div>
  );
}

function MyUploadsTab({ brand }: { brand: Brand }) {
  const { user } = useAuth();
  const [types, setTypes] = useState<string[]>([]);
  const [transactionType, setTransactionType] = useState("All");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [riskFilter, setRiskFilter] = useState<RiskLevel | "">("");
  const resetKey = `${user?.branch ?? ""}|${brand}|${transactionType}|${startDate}|${endDate}|${riskFilter}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<UploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleteRequests, setDeleteRequests] = useState<DeleteRequest[]>([]);
  const [requesting, setRequesting] = useState<UploadRecord | null>(null);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  function refreshDeleteRequests() {
    // This only annotates the uploads currently on screen with their
    // request status (not a browsable history view), so one reasonably
    // large page covers it without needing its own pagination UI.
    listMyDeleteRequests({ page_size: 100 })
      .then((page) => setDeleteRequests(page.items))
      .catch(() => {});
  }

  useEffect(() => {
    refreshDeleteRequests();
  }, []);

  // Most recent request per upload - an in-flight one (pending or
  // reviewed) takes priority over an older decided one (a rejected
  // request can be re-filed, so a newer in-flight request should win over
  // a stale rejected badge).
  const latestRequestByUpload = useMemo(() => {
    const inFlight = (status: string) => status === "pending" || status === "reviewed";
    const map = new Map<string, DeleteRequest>();
    for (const r of deleteRequests) {
      const existing = map.get(r.upload_doc_id);
      if (!existing || (inFlight(r.status) && !inFlight(existing.status))) {
        map.set(r.upload_doc_id, r);
      }
    }
    return map;
  }, [deleteRequests]);

  function openRequestDelete(u: UploadRecord) {
    setRequesting(u);
    setReason("");
  }

  async function submitDeleteRequest() {
    if (!requesting) return;
    const value = reason.trim();
    if (!value) return;
    setSubmitting(true);
    try {
      await createDeleteRequest(requesting.doc_id, value);
      setRequesting(null);
      refreshDeleteRequests();
      setDialog({
        kind: "success",
        title: "Request Sent",
        message: "Your admin will review this and decide whether to delete it.",
      });
    } catch (err: any) {
      setDialog({
        kind: "error",
        title: "Request Failed",
        message: err?.response?.data?.detail || "Could not send the delete request.",
      });
    } finally {
      setSubmitting(false);
    }
  }

  useEffect(() => {
    setTransactionType("All");
    getVisibleTransactionTypes(brand)
      .then((res) => setTypes(res.types))
      .catch(() => {});
  }, [brand]);

  useEffect(() => {
    if (!user?.branch) return;
    setError(null);
    setLoading(true);
    listUploads({
      branch: user.branch,
      transaction_type: transactionType === "All" ? undefined : transactionType,
      start_date: startDate || undefined,
      end_date: endDate || undefined,
      brand,
      risk_level: riskFilter || undefined,
      cursor,
      page_size: 10,
    })
      .then(setData)
      .catch(() => setError("Could not load uploads"))
      .finally(() => setLoading(false));
  }, [user?.branch, brand, transactionType, startDate, endDate, riskFilter, cursor]);

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {requesting && (
        <Modal onClose={() => setRequesting(null)}>
          <div className="p-6 space-y-4">
            <div>
              <h3 className="text-base font-bold text-slate-900">Request Delete</h3>
              <p className="text-sm text-slate-600 mt-1">
                Your admin will review "{requesting.filename}" and this reason before deciding.
              </p>
            </div>
            <Field label="Reason">
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={3}
                maxLength={500}
                autoFocus
                placeholder="e.g. Wrong image uploaded by mistake"
                className={`${inputClass} resize-none`}
              />
            </Field>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => setRequesting(null)} className="flex-1 justify-center">
                Cancel
              </Button>
              <Button
                variant="danger"
                onClick={submitDeleteRequest}
                loading={submitting}
                disabled={!reason.trim()}
                className="flex-1 justify-center"
              >
                Send Request
              </Button>
            </div>
          </div>
        </Modal>
      )}

      <PageHeader title="My Uploads" description="View and filter transaction images you've submitted" />

      <DailyReportCard branch={user?.branch ?? ""} brand={brand} />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Transaction Type">
          <select
            value={transactionType}
            onChange={(e) => setTransactionType(e.target.value)}
            className={`${inputClass} py-1.5`}
          >
            <option value="All">All</option>
            {types.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </Field>
        <Field label="From">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className={`${inputClass} py-1.5`}
          />
        </Field>
        <Field label="To">
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className={`${inputClass} py-1.5`}
          />
        </Field>
        <Field label="KYC Risk">
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value as RiskLevel | "")}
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
      </Card>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">My Uploads</h2>
          <div className="flex items-center gap-2">
            {loading && <Spinner size={14} className="text-slate-400" />}
            <Badge tone="red">{brand}</Badge>
          </div>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(data || !error) && (
          <>
            {/* Lets the table scroll horizontally within the card on narrow
                viewports instead of blowing out the whole page layout
                (sidebar included) - this table has enough columns that it
                doesn't fit a typical laptop width once every column has
                real content. */}
            <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 pr-4 font-semibold">Date</th>
                  <th className="py-2 pr-4 font-semibold">Type</th>
                  <th className="py-2 pr-4 font-semibold">Uploaded By</th>
                  <th className="py-2 pr-4 font-semibold">File Name</th>
                  <th className="py-2 pr-4 font-semibold">Customer</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 font-semibold"></th>
                </tr>
              </thead>
              <tbody>
                {!data && <TableSkeleton columns={7} />}
                {data?.items.map((u: UploadRecord) => {
                  const request = latestRequestByUpload.get(u.doc_id);
                  const isPending = request?.status === "pending" || request?.status === "reviewed";
                  return (
                    <tr key={u.doc_id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60 transition-colors">
                      <td className="py-2.5 pr-4 text-slate-900">{u.date}</td>
                      <td className="py-2.5 pr-4 text-slate-600">
                        {u.transaction_type}
                        {u.customer_transaction_type && (
                          <div className="text-[11px] text-slate-400">for {u.customer_transaction_type}</div>
                        )}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-600">{u.uploaded_by}</td>
                      <td className="py-2.5 pr-4 text-slate-600 max-w-[22rem] truncate" title={u.filename}>
                        {u.filename}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-600 max-w-[14rem] truncate">
                        {u.customer_name ? (
                          <span className="inline-flex items-center gap-1.5" title={u.customer_name}>
                            <span className="truncate">{u.customer_name}</span>
                            {u.risk_level && <RiskBadge level={u.risk_level} />}
                          </span>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                      <td className="py-2.5 pr-4">
                        {request?.status === "pending" && <Badge tone="amber">Review</Badge>}
                        {request?.status === "reviewed" && <Badge tone="blue">Approve</Badge>}
                        {request?.status === "rejected" && (
                          <span title={request.decision_note || undefined}>
                            <Badge tone="red">Rejected</Badge>
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 text-right">
                        <ActionMenu
                          items={[
                            { label: "View File", onClick: () => window.open(u.image_url, "_blank", "noreferrer") },
                            ...(!isPending
                              ? [{ label: "Request Delete", onClick: () => openRequestDelete(u), tone: "danger" as const }]
                              : []),
                          ]}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            </div>
            {data?.items.length === 0 && (
              <EmptyState icon={<DocumentsIcon className="w-5 h-5 text-slate-400" />} title="No uploads found" />
            )}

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

function MemosTab({ brand }: { brand: Brand }) {
  return <MemosPanel canManage={false} brand={brand} />;
}

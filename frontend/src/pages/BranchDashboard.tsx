import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import axios from "axios";
import { PHOTO_ACCEPT } from "../lib/files";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { useTabParam } from "../lib/useTabParam";
import { manilaTodayIso } from "../lib/date";
import { useCursorPagination } from "../lib/cursorPagination";
import { ActionMenu } from "../components/ActionMenu";
import { BranchSidebar, type BranchNavItem } from "../components/branch/BranchSidebar";
import { Labeled, PAGE_X, PageTop, controlClass, dayLabel } from "../components/branch/pageParts";
import { PhotoPicker } from "../components/branch/PhotoPicker";
import { DailyReportCard } from "../components/DailyReportCard";
import { Dialog } from "../components/Dialog";
import { MemosPanel } from "../components/MemosPanel";
import { ReconciliationBanner } from "../components/ReconciliationBanner";
import { RiskBadge } from "../components/RiskBadge";
import { Spinner } from "../components/Spinner";
import { Button, CursorPagination, Field, Modal, Badge, EmptyState, TableSkeleton, inputClass } from "../components/ui";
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
  low: "bg-green-700 text-white",
  medium: "bg-amber-700 text-white",
  high: "bg-red-600 text-white",
};

export function BranchDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useTabParam<Tab>("upload");
  const [brand, setBrand] = useState<Brand>("Brand A");
  const [unreadMemos, setUnreadMemos] = useState(0);

  useLayoutEffect(() => {
    document.documentElement.classList.add("branch-ui");
    return () => document.documentElement.classList.remove("branch-ui");
  }, []);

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

  const navItems: BranchNavItem<Tab>[] = [
    { key: "upload", label: "Upload", icon: <UploadCloudIcon /> },
    { key: "uploads", label: "My Uploads", icon: <DocumentsIcon /> },
    { key: "memos", label: "Memos", icon: <MemoIcon />, count: unreadMemos },
  ];

  return (
    <div className="min-h-dvh md:h-dvh md:overflow-hidden flex flex-col md:flex-row bg-slate-50 text-slate-900">
      <BranchSidebar
        title={user?.branch ?? ""}
        subtitle={String(user?.corporations ?? "")}
        brand={brand}
        onBrandChange={setBrand}
        items={navItems}
        active={tab}
        onChange={handleTabChange}
        onLogout={handleLogout}
      />

      <main className="flex-1 min-w-0 flex flex-col md:overflow-y-auto">
        {tab === "upload" && <UploadTab brand={brand} />}
        {tab === "uploads" && <MyUploadsTab brand={brand} />}
        {tab === "memos" && <MemosTab brand={brand} />}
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
  // Set when an upload fails partway, so retrying the same photos stays part
  // of the same submission and its lotes are not counted twice.
  const failedBatch = useRef<{ id: string; files: File[] } | null>(null);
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

    const isRetry = failedBatch.current?.files.some((f) => files.includes(f));
    const batchId = isRetry && failedBatch.current ? failedBatch.current.id : crypto.randomUUID();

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
          upload_batch_id: batchId,
        });
        setProgress({ done: i + 1, total: files.length });
      }
      setDialog({
        kind: "success",
        title: "Upload Successful",
        message: `Uploaded ${files.length} file(s) to ${brand} successfully.`,
      });
      failedBatch.current = null;
      setFiles([]);
      setLotes("");
      setFirstName("");
      setMiddleName("");
      setLastName("");
      setRiskLevel("");
      setDuplicateMatches([]);
      setDuplicateAcknowledged(false);
    } catch (err) {
      const reason = axios.isAxiosError(err) ? err.response?.data?.detail : undefined;
      failedBatch.current = { id: batchId, files };
      setDialog({
        kind: "error",
        title: "Upload Failed",
        message:
          typeof reason === "string"
            ? reason
            : "Upload failed partway through. Please check and retry any missing files.",
      });
    } finally {
      setProgress(null);
    }
  }

  const photoCount = `${files.length} ${files.length === 1 ? "photo" : "photos"}`;

  return (
    <form onSubmit={handleSubmit} className="flex-1 flex flex-col">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}

      <PageTop title="Upload transaction" />

      <div className={`${PAGE_X} mb-4 empty:hidden`}>
        <ReconciliationBanner branch={user?.branch ?? ""} brand={brand} date={date} wide />
      </div>

      <div className={`${PAGE_X} flex-1 flex flex-col`}>
        <div className="flex-1 bg-white border border-slate-200 rounded-2xl lg:grid lg:grid-cols-[340px_minmax(0,1fr)] xl:grid-cols-[372px_minmax(0,1fr)]">
          <div className="p-5 lg:p-7 grid gap-4.5 content-start border-b lg:border-b-0 lg:border-r border-slate-200">
            {loadError && (
              <p role="alert" className="text-sm text-red-600">
                {loadError}
              </p>
            )}

            <Labeled label="Transaction type">
              <select
                value={transactionType}
                onChange={(e) => setTransactionType(e.target.value)}
                disabled={typesLoading}
                className={controlClass}
              >
                {types.map((t) => (
                  <option key={t.name} value={t.name}>
                    {t.name}
                  </option>
                ))}
              </select>
            </Labeled>

            {requiresLotes && (
              <Labeled label="Lotes">
                <input
                  type="text"
                  inputMode="numeric"
                  value={lotes}
                  onChange={(e) => setLotes(e.target.value.replace(/\D/g, ""))}
                  placeholder="Enter lotes"
                  className={controlClass}
                />
              </Labeled>
            )}

            {requiresCustomerName && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <Labeled label="First name">
                    <input
                      type="text"
                      value={firstName}
                      onChange={(e) => setFirstName(e.target.value)}
                      required
                      className={controlClass}
                    />
                  </Labeled>
                  <Labeled label="Last name">
                    <input
                      type="text"
                      value={lastName}
                      onChange={(e) => setLastName(e.target.value)}
                      required
                      className={controlClass}
                    />
                  </Labeled>
                </div>
                {duplicateChecking && (
                  <div className="text-xs text-slate-500 flex items-center gap-1.5">
                    <Spinner size={12} />
                    Checking for an existing record...
                  </div>
                )}
                {!duplicateChecking && duplicateMatches.length > 0 && (
                  <div className="bg-amber-50 border border-amber-200 rounded-xl p-3.5 space-y-3">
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
                <Labeled label="Middle name (optional)">
                  <input
                    type="text"
                    value={middleName}
                    onChange={(e) => setMiddleName(e.target.value)}
                    className={controlClass}
                  />
                </Labeled>
                <Labeled label="Customer's transaction">
                  <select
                    value={customerTransactionType}
                    onChange={(e) => setCustomerTransactionType(e.target.value)}
                    disabled={typesLoading}
                    className={controlClass}
                  >
                    {customerTransactionTypeOptions.map((t) => (
                      <option key={t.name} value={t.name}>
                        {t.name}
                      </option>
                    ))}
                  </select>
                </Labeled>
                <div>
                  <span id="risk-label" className="block text-[13px] font-medium text-slate-700 mb-1.5">
                    Risk level
                  </span>
                  <div
                    role="group"
                    aria-labelledby="risk-label"
                    className="grid grid-cols-3 divide-x divide-slate-300 border border-slate-300 rounded-lg overflow-hidden"
                  >
                    {RISK_LEVEL_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        aria-pressed={riskLevel === opt.value}
                        onClick={() => setRiskLevel(opt.value)}
                        className={`h-[42px] text-sm font-medium transition-colors focus-visible:-outline-offset-2 ${
                          riskLevel === opt.value ? RISK_SELECTED_CLASSES[opt.value] : "text-slate-600 hover:bg-slate-100"
                        }`}
                      >
                        {opt.label.replace(" Risk", "")}
                      </button>
                    ))}
                  </div>
                </div>
              </>
            )}

            <Labeled label="Date">
              <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className={controlClass} />
            </Labeled>

            <Labeled label="Your name">
              <input
                type="text"
                value={uploadedBy}
                onChange={(e) => setUploadedBy(e.target.value)}
                placeholder="Enter your name"
                className={controlClass}
              />
            </Labeled>
          </div>

          <PhotoPicker
            files={files}
            onChange={setFiles}
            maxFileSize={MAX_FILE_SIZE}
            accept={PHOTO_ACCEPT}
            disabled={!!progress}
          />
        </div>
      </div>

      <div
        className={`${PAGE_X} sticky bottom-0 z-10 mt-6 py-3 bg-slate-100 border-t border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2 sm:gap-5`}
      >
        <p className="text-sm min-w-0 truncate" aria-live="polite">
          {progress
            ? `Uploading, ${progress.done} of ${progress.total} done`
            : files.length > 0
              ? `${transactionType}, ${brand}`
              : "Add at least one photo to upload"}
        </p>
        <Button
          type="submit"
          variant="danger"
          loading={!!progress}
          disabled={files.length === 0}
          className="h-11 w-full sm:w-auto sm:min-w-58"
        >
          {progress ? "Uploading..." : files.length > 0 ? `Upload ${photoCount} to ${brand}` : `Upload to ${brand}`}
        </Button>
      </div>
    </form>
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
    <div className="pb-8">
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

      <PageTop title="My Uploads" actions={<DailyReportCard branch={user?.branch ?? ""} brand={brand} compact />} />

      <div className={PAGE_X}>
        <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="grid grid-cols-2 sm:flex sm:flex-wrap items-end gap-3 px-5 py-4 border-b border-slate-200">
            <Labeled label="Transaction type" className="sm:w-44 xl:w-58">
              <select
                value={transactionType}
                onChange={(e) => setTransactionType(e.target.value)}
                className={controlClass}
              >
                <option value="All">All types</option>
                {types.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </Labeled>
            <Labeled label="KYC risk" className="sm:w-32 xl:w-40 sm:order-last">
              <select
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value as RiskLevel | "")}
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
            <Labeled label="From" className="sm:w-36 xl:w-40">
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className={controlClass}
              />
            </Labeled>
            <Labeled label="To" className="sm:w-36 xl:w-40">
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className={controlClass}
              />
            </Labeled>
            {loading && <Spinner size={16} className="text-slate-500 mb-3.5 order-last" />}
          </div>

          {error && (
            <p role="alert" className="px-5 py-4 text-sm text-red-600">
              {error}
            </p>
          )}
          {(data || !error) && (
            <>
              {/* Columns without room move under the file name (or the type, on
                  phones), so this should not need sideways scrolling.
                  overflow-y-hidden is deliberate: with only overflow-x set,
                  browsers make overflow-y "auto" too and can show a stray
                  vertical scrollbar. The 3-dot menu is portaled to
                  document.body (see Dropdown.tsx), so nothing gets clipped. */}
              <div className="@container relative overflow-x-auto overflow-y-hidden">
                <table className="w-full text-sm [&_td]:px-3 [&_th]:px-3 [&_tr>:first-child]:pl-5 [&_tr>:last-child]:pr-5 [&_td]:whitespace-nowrap [&_th]:whitespace-nowrap">
                  <thead>
                    <tr className="text-left text-[13px] bg-slate-100">
                      <th className="py-3.5 font-semibold">Type</th>
                      <th className="hidden @min-[560px]:table-cell py-3.5 font-semibold">
                        <span className="block min-w-40">File name</span>
                      </th>
                      <th className="hidden @min-[1010px]:table-cell py-3.5 font-semibold">Customer</th>
                      <th className="hidden @min-[1010px]:table-cell py-3.5 font-semibold">Uploaded by</th>
                      <th className="py-3.5 font-semibold">Status</th>
                      <th className="py-3.5">
                        <span className="sr-only">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {!data && <TableSkeleton columns={6} />}
                    {data?.items.map((u: UploadRecord, i) => {
                      const request = latestRequestByUpload.get(u.doc_id);
                      const isPending = request?.status === "pending" || request?.status === "reviewed";
                      const customer = u.customer_name && (
                        <span className="flex items-center gap-2 min-w-0" title={u.customer_name}>
                          <span className="truncate max-w-44">{u.customer_name}</span>
                          {u.risk_level && <RiskBadge level={u.risk_level} />}
                        </span>
                      );
                      const folded = (
                        <>
                          {customer}
                          <span className="block truncate mt-0.5 text-xs text-slate-500">{u.uploaded_by}</span>
                        </>
                      );
                      // Records arrive newest upload first, so a backdated one
                      // can sit between two of another day. Start a new day row
                      // whenever the date changes rather than reordering them.
                      const newDay = i === 0 || data.items[i - 1].date !== u.date;
                      return (
                        <Fragment key={u.doc_id}>
                          {newDay && (
                            <tr className="bg-slate-50 border-t border-slate-200">
                              <th colSpan={6} scope="colgroup" className="py-2 text-left text-[13px] font-semibold">
                                {dayLabel(u.date)}
                              </th>
                            </tr>
                          )}
                          <tr className="border-t border-slate-100 hover:bg-slate-50 transition-colors">
                            <td className="py-3 max-w-0 w-full @min-[560px]:max-w-none @min-[560px]:w-auto">
                              <span className="block truncate">{u.transaction_type}</span>
                              {u.customer_transaction_type && (
                                <span className="block truncate text-xs text-slate-500">
                                  for {u.customer_transaction_type}
                                </span>
                              )}
                              <div className="@min-[560px]:hidden">
                                <span className="block truncate text-slate-600">{u.filename}</span>
                                {folded}
                              </div>
                            </td>
                            <td className="hidden @min-[560px]:table-cell py-3 w-full max-w-0">
                              <span className="block truncate text-slate-600" title={u.filename}>
                                {u.filename}
                              </span>
                              <div className="@min-[1010px]:hidden">{folded}</div>
                            </td>
                            <td className="hidden @min-[1010px]:table-cell py-3">{customer}</td>
                            <td className="hidden @min-[1010px]:table-cell py-3">
                              <span className="block truncate max-w-40" title={u.uploaded_by}>
                                {u.uploaded_by}
                              </span>
                            </td>
                            <td className="py-3">
                              {request?.status === "pending" && <Badge tone="amber">Review</Badge>}
                              {request?.status === "reviewed" && <Badge tone="slate">Approve</Badge>}
                              {request?.status === "rejected" && (
                                <span title={request.decision_note || undefined}>
                                  <Badge tone="red">Rejected</Badge>
                                </span>
                              )}
                            </td>
                            <td className="py-2 text-right">
                              <ActionMenu
                                items={[
                                  {
                                    label: "View file",
                                    onClick: () => window.open(u.image_url, "_blank", "noreferrer"),
                                  },
                                  ...(!isPending
                                    ? [
                                        {
                                          label: "Request delete",
                                          onClick: () => openRequestDelete(u),
                                          tone: "danger" as const,
                                        },
                                      ]
                                    : []),
                                ]}
                              />
                            </td>
                          </tr>
                        </Fragment>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {data?.items.length === 0 && (
                <EmptyState
                  icon={<DocumentsIcon className="w-5 h-5 text-slate-500" />}
                  title="No uploads found"
                  description={
                    transactionType !== "All" || startDate || endDate || riskFilter
                      ? "Try a different type, date or risk."
                      : undefined
                  }
                />
              )}

              {data && (
                <div className="px-5 pb-3.5 empty:hidden [&>div]:mt-0 border-t border-slate-200 [&>div]:border-0">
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
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function MemosTab({ brand }: { brand: Brand }) {
  return (
    <div className="pb-8">
      <PageTop title="Memos" />
      <div className={PAGE_X}>
        <MemosPanel canManage={false} brand={brand} plain />
      </div>
    </div>
  );
}

import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { DOCUMENT_ACCEPT } from "../lib/files";
import { useTabParam } from "../lib/useTabParam";
import { useCursorPagination } from "../lib/cursorPagination";
import { AboutUsButton } from "../components/AboutUsButton";
import { ConfirmDialog, Dialog } from "../components/Dialog";
import { FileDropZone } from "../components/FileDropZone";
import { SearchableSelect } from "../components/SearchableSelect";
import { Spinner } from "../components/Spinner";
import { Sidebar, type SidebarNavItem } from "../components/Sidebar";
import {
  Button,
  Card,
  CursorPagination,
  EmptyState,
  Field,
  PageHeader,
  TableSkeleton,
  inputClass,
} from "../components/ui";
import { DocumentsIcon, UploadCloudIcon } from "../components/icons";
import {
  createCashManagementUpload,
  deleteCashManagementUpload,
  getCashManagementConfig,
  listCashManagementCorporations,
  listCashManagementUploads,
  type CashManagementConfig,
  type CashManagementUpload,
  type CashManagementUploadsPage,
} from "../lib/api";

const MAX_FILE_SIZE = 50 * 1024 * 1024;
type Tab = "upload" | "uploads";

export function NdaDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useTabParam<Tab>("upload");

  async function handleLogout() {
    await signOut();
    navigate("/login");
  }

  const navItems: SidebarNavItem<Tab>[] = [
    { key: "upload", label: "Upload", icon: <UploadCloudIcon /> },
    { key: "uploads", label: "My Uploads", icon: <DocumentsIcon /> },
  ];

  return (
    <div className="min-h-dvh md:h-dvh md:overflow-hidden bg-slate-50 flex flex-col md:flex-row">
      <Sidebar
        roleLabel="Cash Management"
        subtitle={<>{user?.username}</>}
        footerExtra={<AboutUsButton />}
        items={navItems}
        active={tab}
        onChange={setTab}
        onLogout={handleLogout}
      />

      <main className="flex-1 min-w-0 p-4 sm:p-6 xl:p-8 md:overflow-y-auto">
        <div className={`${tab === "uploads" ? "max-w-5xl" : "max-w-3xl"} mx-auto space-y-5`}>
          {tab === "upload" && <UploadTab />}
          {tab === "uploads" && <MyUploadsTab />}
        </div>
      </main>
    </div>
  );
}

function UploadTab() {
  const [config, setConfig] = useState<CashManagementConfig | null>(null);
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
    getCashManagementConfig()
      .then((cfg) => {
        setConfig(cfg);
        setTransactionType(cfg.transactions[0] ?? "");
      })
      .catch(() => setConfigError("Could not load transaction types"));
    listCashManagementCorporations()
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

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!corporation) {
      setDialog({ kind: "error", title: "Missing Corporation", message: "Please select a corporation." });
      return;
    }
    if (!transactionType) {
      setDialog({ kind: "error", title: "Missing Transaction Type", message: "Please select a transaction type." });
      return;
    }
    if (subOptions.length > 0 && !subCategory) {
      setDialog({ kind: "error", title: "Missing Sub-Category", message: `Please select a ${transactionType} type.` });
      return;
    }
    if (!uploadedBy.trim()) {
      setDialog({ kind: "error", title: "Missing Name", message: "Please enter who is uploading." });
      return;
    }
    if (files.length === 0) {
      setDialog({ kind: "error", title: "No Files Selected", message: "Please choose at least one file." });
      return;
    }

    setProgress({ done: 0, total: files.length });
    try {
      for (let i = 0; i < files.length; i++) {
        await createCashManagementUpload({
          corporation,
          transaction_type: transactionType,
          sub_category: subOptions.length > 0 ? subCategory : undefined,
          uploaded_by: uploadedBy.trim(),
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

        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-red-50 text-red-600 flex items-center justify-center shrink-0">
            <UploadCloudIcon className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900">Upload Document</h2>
            <p className="text-xs text-slate-400">Cash Management</p>
          </div>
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

        <Field label="Transaction Type">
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
          <Field label={`${transactionType} Type`}>
            <select value={subCategory} onChange={(e) => setSubCategory(e.target.value)} className={inputClass}>
              {subOptions.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </Field>
        )}

        <Field label="Uploaded By">
          <input
            value={uploadedBy}
            onChange={(e) => setUploadedBy(e.target.value)}
            placeholder="Enter your name"
            className={inputClass}
          />
        </Field>

        <Field label="Files">
          <FileDropZone files={files} onChange={setFiles} maxFileSize={MAX_FILE_SIZE} accept={DOCUMENT_ACCEPT} />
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

function MyUploadsTab() {
  const [corporations, setCorporations] = useState<string[]>([]);
  const [corporation, setCorporation] = useState("All");
  const [transactionTypes, setTransactionTypes] = useState<string[]>([]);
  const [transactionType, setTransactionType] = useState("All");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [search, setSearch] = useState("");
  const resetKey = `${corporation}|${transactionType}|${startDate}|${endDate}|${search}`;
  const { cursor, pageNumber, canPrev, next, prev } = useCursorPagination(resetKey);
  const [data, setData] = useState<CashManagementUploadsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<CashManagementUpload | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  useEffect(() => {
    listCashManagementCorporations()
      .then(setCorporations)
      .catch(() => {});
    getCashManagementConfig()
      .then((cfg) => setTransactionTypes(cfg.transactions))
      .catch(() => {});
  }, []);

  function fetchPage() {
    setError(null);
    setLoading(true);
    listCashManagementUploads({
      corporation: corporation === "All" ? undefined : corporation,
      transaction_type: transactionType === "All" ? undefined : transactionType,
      start_date: startDate || undefined,
      end_date: endDate || undefined,
      search: search || undefined,
      cursor,
      page_size: 15,
    })
      .then(setData)
      .catch(() => setError("Could not load uploads"))
      .finally(() => setLoading(false));
  }

  useEffect(fetchPage, [corporation, transactionType, startDate, endDate, search, cursor]);

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteCashManagementUpload(deleting.doc_id);
      setDeleting(null);
      fetchPage();
      setDialog({ kind: "success", title: "Deleted", message: "Document removed." });
    } catch {
      setDeleting(null);
      setDialog({ kind: "error", title: "Delete Failed", message: "Could not delete this document." });
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {deleting && (
        <ConfirmDialog
          title="Delete Document"
          message={`Permanently delete "${deleting.file_name}"? This cannot be undone.`}
          onConfirm={handleDelete}
          onCancel={() => setDeleting(null)}
        />
      )}

      <PageHeader title="My Uploads" description="Documents you've filed under Cash Management" />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Corporation">
          <select
            value={corporation}
            onChange={(e) => setCorporation(e.target.value)}
            className={`${inputClass} py-1.5 min-w-[14rem]`}
          >
            <option value="All">All Corporations</option>
            {corporations.map((c) => (
              <option key={c} value={c}>
                {c}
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
            <option value="All">All Types</option>
            {transactionTypes.map((t) => (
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
        <Field label="Search" className="flex-1 min-w-[12rem]">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filename or uploaded by..."
            className={`${inputClass} py-1.5`}
          />
        </Field>
      </Card>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">Uploads</h2>
          {loading && <Spinner size={14} className="text-slate-400" />}
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(data || !error) && (
          <>
            <div className="table-fit table-fit-wide">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2 font-semibold">Date</th>
                    <th className="py-2 font-semibold">Corporation</th>
                    <th className="py-2 font-semibold">Transaction Type</th>
                    <th className="py-2 font-semibold">Uploaded By</th>
                    <th className="py-2 font-semibold">File</th>
                    <th className="py-2 font-semibold"></th>
                  </tr>
                </thead>
                <tbody>
                  {!data && <TableSkeleton columns={6} />}
                  {data?.items.map((u: CashManagementUpload) => (
                    <tr key={u.doc_id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60 transition-colors">
                      <td data-label="Date" className="py-2.5 text-slate-900">{u.upload_date}</td>
                      <td data-label="Corporation" className="py-2.5 text-slate-600">{u.corporation}</td>
                      <td data-label="Transaction Type" className="py-2.5 text-slate-600">{u.transaction_type}</td>
                      <td data-label="Uploaded By" className="py-2.5 text-slate-600">{u.uploaded_by}</td>
                      <td data-label="File" className="py-2.5">
                        <a
                          href={u.file_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-red-600 hover:underline font-medium"
                        >
                          {u.file_name}
                        </a>
                      </td>
                      <td className="py-2.5 text-right">
                        <button
                          onClick={() => setDeleting(u)}
                          className="text-xs font-semibold text-red-500 hover:underline"
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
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

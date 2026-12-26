import { useEffect, useLayoutEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { DOCUMENT_ACCEPT } from "../lib/files";
import { useTabParam } from "../lib/useTabParam";
import { useCursorPagination } from "../lib/cursorPagination";
import { Dialog } from "../components/Dialog";
import { FileDropZone } from "../components/FileDropZone";
import { LazyThumbnail } from "../components/LazyThumbnail";
import { MemosPanel } from "../components/MemosPanel";
import { SearchableSelect } from "../components/SearchableSelect";
import { Spinner } from "../components/Spinner";
import { BranchSidebar, type BranchNavItem } from "../components/branch/BranchSidebar";
import { ComplianceUploads } from "../components/uploads/ComplianceUploads";
import { Badge, Button, Card, CursorPagination, Field, PageHeader, UploadCardSkeleton, inputClass } from "../components/ui";
import { DocumentsIcon, MemoIcon, ShieldIcon, UploadCloudIcon } from "../components/icons";
import {
  createHeadOfficeUpload,
  getHeadOfficeConfig,
  getUnreadMemoCount,
  listHeadOfficeCorporations,
  listHeadOfficeUploads,
  markMemosRead,
  type Brand,
  type HeadOfficeConfig,
  type HeadOfficeUploadsPage,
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

export function HeadOfficeDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const liaison = isLiaisonCompliance(user?.department, user?.role);
  const [tab, setTab] = useTabParam<Tab>("upload");
  const [brand, setBrand] = useState<Brand>("Brand A");
  const [unreadMemos, setUnreadMemos] = useState(0);

  useLayoutEffect(() => {
    document.documentElement.classList.add("branch-ui", "dense-ui");
    return () => document.documentElement.classList.remove("branch-ui", "dense-ui");
  }, []);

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

  const navItems: BranchNavItem<Tab>[] = [
    { key: "upload", label: "Upload", icon: <UploadCloudIcon /> },
    { key: "uploads", label: "My Uploads", icon: <DocumentsIcon /> },
    { key: "memos", label: "Memos", icon: <MemoIcon />, count: unreadMemos },
    ...(liaison ? [{ key: "kyc" as Tab, label: "Branch Uploads", icon: <ShieldIcon /> }] : []),
  ];

  return (
    <div className="min-h-dvh md:h-dvh md:overflow-hidden flex flex-col md:flex-row bg-slate-50 text-slate-900">
      <BranchSidebar
        title={user?.display_name ?? user?.username ?? ""}
        subtitle={user?.department ?? "Head Office"}
        brand={brand}
        onBrandChange={setBrand}
        items={navItems}
        active={tab}
        onChange={handleTabChange}
        onLogout={handleLogout}
        itDesk={false}
      />

      <main className="flex-1 min-w-0 md:overflow-y-auto">
        {tab === "kyc" && liaison ? (
          <ComplianceUploads brand={brand} />
        ) : tab === "memos" ? (
          <MemosPanel canManage={false} brand="Brand A" />
        ) : (
          <div className={`${tab === "uploads" ? "max-w-5xl" : "max-w-3xl"} mx-auto space-y-5 dense:space-y-4 p-4 sm:p-6 xl:p-8 dense:p-6`}>
            {tab === "upload" && <UploadTab brand={brand} />}
            {tab === "uploads" && <MyUploadsTab brand={brand} />}
          </div>
        )}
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
              className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04)] p-4 dense:py-3 flex items-center gap-4"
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

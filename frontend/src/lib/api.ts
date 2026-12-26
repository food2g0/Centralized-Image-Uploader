import axios from "axios";
import { manilaTodayIso } from "./date";

// The session lives in an httpOnly cookie now, not in JS-readable storage -
// withCredentials makes the browser send/receive it on cross-origin
// requests (frontend on Vercel, backend on Cloud Run).
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
  withCredentials: true,
});

// The CSRF value lives inside the httpOnly auth cookie's own JWT claims -
// not a separate cookie. (A cookie set by the backend's origin can't be
// read by JS running on the frontend's different origin anyway, which was
// the bug in an earlier version of this.) The backend hands it over once,
// in the login/me JSON response body; this module-level variable is the
// only place it's kept, set via setCsrfToken() from auth.tsx.
let csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

api.interceptors.request.use((config) => {
  const method = (config.method ?? "get").toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && csrfToken) {
    config.headers["X-CSRF-Token"] = csrfToken;
  }
  return config;
});

// A 401 means the session cookie is invalid/expired/missing - bounce to
// login rather than leaving the user stuck on a broken authenticated page.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && window.location.pathname !== "/login") {
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export interface User {
  user_type: "admin" | "supervisor" | "super_admin" | "head_office" | "nda" | "branch";
  username: string;
  display_name?: string;
  group?: string;
  brand?: string;
  role?: string;
  department?: string;
  branch?: string;
  corporations?: string;
  doc_id?: string;
}

export interface LoginResponse {
  user: User;
  csrf_token: string;
}

export async function login(username: string, password: string, remember: boolean): Promise<LoginResponse> {
  const { data } = await api.post<LoginResponse>("/auth/login", { username, password, remember });
  return data;
}

export async function logout(): Promise<void> {
  await api.post("/auth/logout");
}

export async function getCurrentUser(): Promise<LoginResponse> {
  const { data } = await api.get<LoginResponse>("/auth/me");
  return data;
}

// --- Site theme (seasonal, Super Admin-controlled) ---

export type SiteThemeName = "none" | "christmas" | "newyear";

export async function getSiteTheme(): Promise<SiteThemeName> {
  const { data } = await api.get<{ theme: SiteThemeName }>("/theme");
  return data.theme;
}

export async function setSiteTheme(theme: SiteThemeName): Promise<void> {
  await api.post("/theme", { theme });
}

export interface ItTicketSsoResponse {
  redirect_url: string;
  label: string;
}

export async function getItTicketSso(): Promise<ItTicketSsoResponse> {
  const { data } = await api.get<ItTicketSsoResponse>("/auth/it-ticket-sso");
  return data;
}

export interface AdminAccount {
  doc_id: string;
  username: string;
  group?: string;
  brand: string;
  display_name?: string;
  role?: string;
}

export async function listAdmins(): Promise<AdminAccount[]> {
  const { data } = await api.get<AdminAccount[]>("/admins");
  return data;
}

export async function createAdmin(payload: {
  username: string;
  password: string;
  group: string;
  brand: string;
  display_name: string;
  role?: string;
}): Promise<AdminAccount> {
  const { data } = await api.post<AdminAccount>("/admins", payload);
  return data;
}

export async function updateAdmin(
  docId: string,
  payload: Partial<{ username: string; password: string; group: string; brand: string; display_name: string; role: string }>
): Promise<AdminAccount> {
  const { data } = await api.patch<AdminAccount>(`/admins/${docId}`, payload);
  return data;
}

export async function deleteAdmin(docId: string): Promise<void> {
  await api.delete(`/admins/${docId}`);
}

// --- Branch accounts ---

export interface BranchAccount {
  doc_id: string;
  username: string;
  branch: string;
  corporations: string;
  disabled: boolean;
}

export async function listBranchAccounts(): Promise<BranchAccount[]> {
  const { data } = await api.get<BranchAccount[]>("/branch-accounts");
  return data;
}

export async function listScopedCorporations(): Promise<string[]> {
  const { data } = await api.get<string[]>("/branch-accounts/corporations");
  return data;
}

export async function createBranchAccount(payload: {
  password: string;
  branch: string;
  corporations: string;
}): Promise<BranchAccount> {
  const { data } = await api.post<BranchAccount>("/branch-accounts", payload);
  return data;
}

export async function updateBranchAccount(
  docId: string,
  payload: Partial<{ username: string; password: string; branch: string; corporations: string; disabled: boolean }>
): Promise<BranchAccount> {
  const { data } = await api.patch<BranchAccount>(`/branch-accounts/${docId}`, payload);
  return data;
}

export async function deleteBranchAccount(docId: string): Promise<void> {
  await api.delete(`/branch-accounts/${docId}`);
}

export interface AuditEntry {
  doc_id: string;
  actor: string;
  actor_display_name?: string;
  action: string;
  details: Record<string, unknown>;
  brand?: string;
  timestamp: string;
}

export interface AuditPage {
  total_count: number | null;
  page_size: number;
  next_cursor?: string;
  has_more: boolean;
  items: AuditEntry[];
}

export async function getAuditLog(params: {
  brand?: string;
  action?: string;
  actor?: string;
  cursor?: string;
  page_size?: number;
}): Promise<AuditPage> {
  const { data } = await api.get<AuditPage>("/audit", { params });
  return data;
}

// Known action types logged by the backend (see grep across app/*.py for
// log_event(action=...) calls, plus the one-off migration scripts in
// backend/ that also write to Audit_Log) - used to populate the Audit
// Trail filter. Keep this in sync whenever a new log_event call is added -
// an unlisted action still shows up fine under "All Events" (the table
// renders the raw action string either way), it just can't be filtered to
// on its own, which is how most of the entries below went unnoticed for a
// while (2026-12-18 audit-trail-completeness pass).
export const AUDIT_ACTIONS: { value: string; label: string }[] = [
  { value: "login", label: "Login" },
  { value: "logout", label: "Logout" },

  // Uploads
  { value: "upload_created", label: "Upload Created" },
  { value: "upload_updated", label: "Upload Updated" },
  { value: "upload_deleted", label: "Upload Deleted" },
  { value: "uploads_bulk_downloaded", label: "Uploads Bulk Downloaded" },
  { value: "compliance_tags_updated", label: "Compliance Tags Updated" },
  { value: "daily_report_downloaded", label: "Daily Report Downloaded" },
  { value: "cash_management_upload_created", label: "Cash Management Upload Created" },
  { value: "cash_management_upload_deleted", label: "Cash Management Upload Deleted" },
  { value: "head_office_upload_created", label: "Head Office Upload Created" },

  // Delete-request pipeline (branch requests -> admin reviews -> supervisor decides)
  { value: "upload_delete_requested", label: "Delete Requested" },
  { value: "upload_delete_reviewed", label: "Delete Reviewed" },
  { value: "upload_delete_approved", label: "Delete Approved" },
  { value: "upload_delete_rejected", label: "Delete Rejected" },

  // Accounts
  { value: "admin_account_created", label: "Admin Account Created" },
  { value: "admin_account_updated", label: "Admin Account Updated" },
  { value: "admin_account_deleted", label: "Admin Account Deleted" },
  { value: "branch_account_created", label: "Branch Account Created" },
  { value: "branch_account_updated", label: "Branch Account Updated" },
  { value: "branch_account_deleted", label: "Branch Account Deleted" },

  // Memos
  { value: "memo_created", label: "Memo Created" },
  { value: "memo_deleted", label: "Memo Deleted" },

  // Transaction types
  { value: "transaction_type_created", label: "Transaction Type Created" },
  { value: "transaction_type_updated", label: "Transaction Type Updated" },
  { value: "transaction_type_deactivated", label: "Transaction Type Deactivated" },
  { value: "transaction_types_unhide_all", label: "Transaction Types Unhide All" },

  // Branches
  { value: "branch_closed_updated", label: "Branch Closed/Reopened" },
  { value: "branch_registered_updated", label: "Branch Registration Updated" },
  { value: "branch_visibility_updated", label: "Branch Visibility Updated" },
  { value: "branches_unhide_all", label: "Branches Unhide All" },
  { value: "branch_duplicate_merged", label: "Duplicate Branch Merged" },
  { value: "bsp_settings_updated", label: "BSP Settings Updated" },

  // System
  { value: "site_theme_updated", label: "Site Theme Updated" },
  { value: "tkinter_login_disabled", label: "Desktop App Login Disabled" },
];

// Formats an Audit Trail `details` object into a readable one-line string.
// Several log_event calls nest an {old, new} pair (e.g. upload_updated's
// changes.filename) or a plain {field: value} map (e.g. changes on an
// account update) inside details - rendering those with a raw template
// literal produces "[object Object]" instead of the actual values, which is
// what made this column read as unhelpful. This recurses one extra level
// so nested values show their real contents instead.
export function formatAuditValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) {
    return value.length ? value.map(formatAuditValue).join(", ") : "(none)";
  }
  if (typeof value === "object") {
    const obj = value as Record<string, unknown>;
    if ("old" in obj && "new" in obj) {
      return `${formatAuditValue(obj.old)} → ${formatAuditValue(obj.new)}`;
    }
    const entries = Object.entries(obj);
    if (entries.length === 0) return "(none)";
    return entries.map(([k, v]) => `${k}: ${formatAuditValue(v)}`).join(", ");
  }
  return String(value);
}

export function formatAuditDetails(details: Record<string, unknown> | null | undefined): string {
  if (!details) return "";
  return Object.entries(details)
    .map(([k, v]) => `${k}: ${formatAuditValue(v)}`)
    .join(", ");
}

// --- Transaction Types ---

export type Brand = "Brand A" | "Brand B";

export interface VisibleType {
  name: string;
  lotes_required: boolean;
}

export interface VisibleTypesResponse {
  group_key: string;
  types: string[];
  types_detailed: VisibleType[];
}

export async function getVisibleTransactionTypes(brand?: Brand, group?: string): Promise<VisibleTypesResponse> {
  const { data } = await api.get<VisibleTypesResponse>("/transaction-types/visible", { params: { brand, group } });
  return data;
}

export interface TransactionType {
  id: string;
  name: string;
  lotes_required: boolean;
  active: boolean;
  order?: number;
  hidden_groups: string[];
}

export async function listAllTransactionTypes(): Promise<TransactionType[]> {
  const { data } = await api.get<TransactionType[]>("/transaction-types");
  return data;
}

export async function createTransactionType(payload: {
  name: string;
  lotes_required: boolean;
}): Promise<TransactionType> {
  const { data } = await api.post<TransactionType>("/transaction-types", payload);
  return data;
}

export async function updateTransactionType(
  id: string,
  payload: Partial<{ name: string; lotes_required: boolean; active: boolean; hidden_groups: string[] }>
): Promise<TransactionType> {
  const { data } = await api.patch<TransactionType>(`/transaction-types/${id}`, payload);
  return data;
}

export async function unhideAllTransactionTypes(): Promise<{ success: boolean; message: string }> {
  const { data } = await api.post("/transaction-types/unhide-all");
  return data;
}

// --- Branches (Super Admin) ---

export interface BranchRecord {
  branch: string;
  corporations: string[];
  hidden: boolean;
  hidden_groups: string[];
  closed: boolean;
  registered: boolean;
}

export async function listAllBranches(): Promise<BranchRecord[]> {
  const { data } = await api.get<BranchRecord[]>("/branches");
  return data;
}

export async function setBranchVisibility(
  branchName: string,
  hiddenGroups: string[]
): Promise<{ success: boolean }> {
  const { data } = await api.patch(`/branches/${encodeURIComponent(branchName)}/visibility`, {
    hidden_groups: hiddenGroups,
  });
  return data;
}

export async function unhideAllBranches(): Promise<{ success: boolean; message: string }> {
  const { data } = await api.post("/branches/unhide-all");
  return data;
}

export interface BranchActivityItem {
  branch: string;
  corporations: string[];
  last_upload: string | null;
  days_inactive: number | null;
  uploaded_on_date: boolean;
  inactive: boolean;
}

export interface BranchActivity {
  group_key: string;
  date: string;
  total_branches: number;
  inactive_count: number;
  branches: BranchActivityItem[];
}

export async function getBranchActivity(params: { date?: string; brand?: Brand; group?: string } = {}): Promise<BranchActivity> {
  const { data } = await api.get<BranchActivity>("/branches/activity", { params });
  return data;
}

export async function listVisibleBranches(brand?: Brand, group?: string): Promise<string[]> {
  const { data } = await api.get<{ group_key: string; branches: string[] }>("/branches/visible", {
    params: { brand, group },
  });
  return data.branches;
}

// Closing a branch is a reporting tag only (see branch_activity's exclusion
// on the backend) - it doesn't hide the branch from Uploads/dropdowns and
// doesn't touch its login account, so uploads stay browsable either way.
export async function setBranchClosed(branchName: string, closed: boolean): Promise<void> {
  await api.patch(`/branches/${encodeURIComponent(branchName)}/closed`, { closed });
}

export async function listClosedBranches(brand?: Brand): Promise<string[]> {
  const { data } = await api.get<{ branches: string[] }>("/branches/closed", { params: { brand } });
  return data.branches;
}

// "Not registered" is just a tag an admin sets ahead of time - it only
// actually hides anything once Super Admin also turns on bsp-settings'
// hide_unregistered_branches, and even then only under Brand B (BSP mode).
export async function setBranchRegistered(branchName: string, registered: boolean): Promise<void> {
  await api.patch(`/branches/${encodeURIComponent(branchName)}/registered`, { registered });
}

export async function listUnregisteredBranches(brand?: Brand): Promise<string[]> {
  const { data } = await api.get<{ branches: string[] }>("/branches/unregistered", { params: { brand } });
  return data.branches;
}

export async function getBspSettings(): Promise<{ hide_unregistered_branches: boolean }> {
  const { data } = await api.get<{ hide_unregistered_branches: boolean }>("/branches/bsp-settings");
  return data;
}

export async function setBspHideUnregistered(hide: boolean): Promise<void> {
  await api.post("/branches/bsp-settings", { hide_unregistered_branches: hide });
}

// --- Uploads ---

export type RiskLevel = "low" | "medium" | "high";

export const RISK_LEVEL_OPTIONS: { value: RiskLevel; label: string; tone: "green" | "amber" | "red" }[] = [
  { value: "low", label: "Low Risk", tone: "green" },
  { value: "medium", label: "Medium Risk", tone: "amber" },
  { value: "high", label: "High Risk", tone: "red" },
];

// Liaison-Compliance-only watchlist tags for KYC customers - separate from
// the branch's own risk_level tag (see uploads.py's update_compliance_tags).
export const COMPLIANCE_TAG_OPTIONS = [
  "Graylisted",
  "Blacklisted",
  "BSP Circular Letter",
  "Child Pornography",
  "Entity with Notice",
  "Human Trafficking",
  "Limit on Amount",
  "Limit on Transaction Count",
  "Scammer",
  "SEC Advisory",
  "SEC Alert",
  "Sexual Exploitation",
  "Terrorism",
  "Flagged Entities",
  "Whitelisted",
  "Politically Exposed Person",
] as const;
export type ComplianceTag = (typeof COMPLIANCE_TAG_OPTIONS)[number];

// Whitelisted is a clearance marker, not a risk flag - rendering it in the
// same alarming red as every other watchlist tag would read as a
// contradiction right next to "Blacklisted" on the same card.
export function complianceTagClass(tag: ComplianceTag): string {
  return tag === "Whitelisted" ? "bg-emerald-600 text-white" : "bg-red-600 text-white";
}

export interface UploadRecord {
  doc_id: string;
  branch: string;
  corporations: string;
  transaction_type: string;
  date: string;
  uploaded_by: string;
  brand?: Brand;
  image_url: string;
  filename: string;
  palawan_reference?: string;
  customer_name?: string;
  customer_transaction_type?: string;
  risk_level?: RiskLevel;
  compliance_tags?: ComplianceTag[];
  timestamp: string;
}

export interface UploadsPage {
  group_key: string;
  page_size: number;
  next_cursor?: string;
  has_more: boolean;
  items: UploadRecord[];
}

export async function listUploads(params: {
  branch?: string;
  transaction_type?: string;
  start_date?: string;
  end_date?: string;
  brand?: Brand;
  group?: string;
  search?: string;
  corporation?: string;
  risk_level?: RiskLevel;
  cursor?: string;
  page_size?: number;
}): Promise<UploadsPage> {
  const { data } = await api.get<UploadsPage>("/uploads", { params });
  return data;
}

export async function listUploadsCorporations(group: string): Promise<string[]> {
  const { data } = await api.get<string[]>("/uploads/corporations", { params: { group } });
  return data;
}

// Snapshot of a deleted upload's data - the image itself is gone (deleted
// along with the original record), only the transaction metadata survives.
export interface DeletedUploadRecord {
  doc_id: string;
  original_doc_id: string;
  branch: string;
  corporations: string;
  transaction_type: string;
  date: string;
  uploaded_by: string;
  brand?: Brand;
  filename: string;
  palawan_reference?: string;
  customer_name?: string;
  customer_transaction_type?: string;
  risk_level?: RiskLevel;
  compliance_tags?: ComplianceTag[];
  original_timestamp?: string;
  deleted_by: string;
  deleted_by_display_name?: string;
  deleted_at: string;
  deletion_reason?: string;
  deletion_source: "direct" | "delete_request";
}

export interface DeletedUploadsPage {
  page_size: number;
  next_cursor?: string;
  has_more: boolean;
  items: DeletedUploadRecord[];
}

export async function listDeletedUploads(params: {
  brand?: Brand;
  branch?: string;
  corporation?: string;
  transaction_type?: string;
  search?: string;
  start_date?: string;
  end_date?: string;
  cursor?: string;
  page_size?: number;
}): Promise<DeletedUploadsPage> {
  const { data } = await api.get<DeletedUploadsPage>("/deleted-uploads", { params });
  return data;
}

export async function createUpload(payload: {
  file: File;
  branch: string;
  corporation: string;
  transaction_type: string;
  date: string;
  uploaded_by: string;
  brand: Brand;
  palawan_reference?: string;
  customer_first_name?: string;
  customer_middle_name?: string;
  customer_last_name?: string;
  risk_level?: RiskLevel;
  customer_transaction_type?: string;
  /** Same value for every photo in one submission, so its lotes count once. */
  upload_batch_id: string;
}): Promise<UploadRecord> {
  // File bytes go straight to Firebase Storage via a short-lived signed
  // URL instead of being proxied through Cloud Run - cheaper and much
  // faster for large images. Three steps: ask the backend for a signed
  // URL, PUT the raw file to Storage (plain axios, NOT the `api` instance -
  // its withCredentials/CSRF-header interceptor would invalidate the
  // signature), then tell the backend to create the Firestore record.
  const contentType = payload.file.type || "application/octet-stream";

  const { data: signed } = await api.post<{ signed_url: string; storage_path: string }>(
    "/uploads/signed-url",
    {
      branch: payload.branch,
      corporation: payload.corporation,
      filename: payload.file.name,
      content_type: contentType,
      size: payload.file.size,
      date: payload.date,
    }
  );

  await axios.put(signed.signed_url, payload.file, {
    headers: { "Content-Type": contentType },
  });

  const { data } = await api.post<UploadRecord>("/uploads/confirm", {
    storage_path: signed.storage_path,
    filename: payload.file.name,
    branch: payload.branch,
    corporation: payload.corporation,
    transaction_type: payload.transaction_type,
    date: payload.date,
    uploaded_by: payload.uploaded_by,
    brand: payload.brand,
    palawan_reference: payload.palawan_reference,
    customer_first_name: payload.customer_first_name,
    customer_middle_name: payload.customer_middle_name,
    customer_last_name: payload.customer_last_name,
    risk_level: payload.risk_level,
    customer_transaction_type: payload.customer_transaction_type,
    upload_batch_id: payload.upload_batch_id,
  });
  return data;
}

export interface DuplicateCustomerMatch {
  doc_id: string;
  customer_name?: string;
  image_url: string;
  filename: string;
  uploaded_by: string;
  date: string;
  risk_level?: RiskLevel;
}

export async function checkDuplicateCustomer(params: {
  branch: string;
  transaction_type: string;
  first_name: string;
  last_name: string;
}): Promise<DuplicateCustomerMatch[]> {
  const { data } = await api.get<{ matches: DuplicateCustomerMatch[] }>("/uploads/check-duplicate-customer", {
    params,
  });
  return data.matches;
}

// For <img src>: a small copy of the photo (the cookie goes along, same origin).
export function uploadPreviewUrl(docId: string): string {
  return api.getUri({ url: `/uploads/${encodeURIComponent(docId)}/preview` });
}

export async function downloadUploadsZip(docIds: string[], onProgress?: (percent: number | null) => void): Promise<void> {
  const { data } = await api.post(
    "/uploads/download-zip",
    { doc_ids: docIds },
    {
      responseType: "blob",
      onDownloadProgress: onProgress
        ? (e) => onProgress(e.total ? Math.round((e.loaded / e.total) * 100) : null)
        : undefined,
    }
  );
  const url = URL.createObjectURL(data as Blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `uploads_${manilaTodayIso()}.zip`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function updateUpload(docId: string, payload: { filename?: string; date?: string }): Promise<void> {
  await api.patch(`/uploads/${docId}`, payload);
}

export async function updateComplianceTags(docId: string, tags: ComplianceTag[]): Promise<void> {
  await api.patch(`/uploads/${docId}/compliance-tags`, { tags });
}

// --- Delete requests ---
// A branch can't delete its own uploads outright - it files a request with
// a reason, and the corresponding admin (same group/brand scope as the
// upload itself) approves (actually deletes it) or rejects it.

export interface DeleteRequest {
  request_id: string;
  upload_doc_id: string;
  branch: string;
  corporations: string;
  brand: Brand;
  transaction_type: string;
  filename: string;
  image_url: string;
  upload_date: string;
  uploaded_by: string;
  customer_name?: string;
  risk_level?: RiskLevel;
  compliance_tags?: ComplianceTag[];
  requested_by: string;
  reason: string;
  status: "pending" | "reviewed" | "approved" | "rejected";
  requested_at: string;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  review_note?: string | null;
  decided_by?: string | null;
  decided_at?: string | null;
  decision_note?: string | null;
}

export interface DeleteRequestsPage {
  items: DeleteRequest[];
  next_cursor?: string;
  has_more: boolean;
  page_size: number;
}

export async function createDeleteRequest(docId: string, reason: string): Promise<DeleteRequest> {
  const { data } = await api.post<DeleteRequest>("/delete-requests", { doc_id: docId, reason });
  return data;
}

export async function listMyDeleteRequests(params: {
  cursor?: string;
  page_size?: number;
} = {}): Promise<DeleteRequestsPage> {
  const { data } = await api.get<DeleteRequestsPage>("/delete-requests/mine", { params });
  return data;
}

export async function listDeleteRequests(params: {
  brand?: Brand;
  status?: string;
  transaction_type?: string;
  search?: string;
  cursor?: string;
  page_size?: number;
}): Promise<DeleteRequestsPage> {
  const { data } = await api.get<DeleteRequestsPage>("/delete-requests", { params });
  return data;
}

// Powers the sidebar nav badge - a true total (not one page's worth), kept
// as its own cheap endpoint since pending volume stays naturally small
// (see backend/app/delete_requests.py's pending_delete_request_count).
export async function getPendingDeleteRequestCount(): Promise<number> {
  const { data } = await api.get<{ count: number }>("/delete-requests/pending-count");
  return data.count;
}

export async function reviewDeleteRequest(requestId: string, approve: boolean, note?: string): Promise<void> {
  await api.post(`/delete-requests/${requestId}/review`, { approve, note });
}

export async function decideDeleteRequest(requestId: string, approve: boolean, note?: string): Promise<void> {
  await api.post(`/delete-requests/${requestId}/decide`, { approve, note });
}

// --- Memos ---

export interface Memo {
  doc_id: string;
  title: string;
  description: string;
  filename: string;
  url: string;
  uploaded_by: string;
  brand?: Brand;
  uploaded_at: string;
}

// Memos are a Brand A-only feature - Brand B has no memo board at all.
export interface MemosPage {
  items: Memo[];
  next_cursor?: string;
  has_more: boolean;
  page_size: number;
}

export async function listMemos(brand: Brand, params: { cursor?: string; page_size?: number } = {}): Promise<MemosPage> {
  const { data } = await api.get<MemosPage>("/memos", { params: { brand, ...params } });
  return data;
}

export async function getUnreadMemoCount(brand: Brand): Promise<number> {
  const { data } = await api.get<{ unread: number }>("/memos/unread-count", { params: { brand } });
  return data.unread;
}

export async function markMemosRead(): Promise<void> {
  await api.post("/memos/mark-read");
}

export async function createMemo(payload: {
  title: string;
  description?: string;
  file: File;
}): Promise<Memo> {
  const form = new FormData();
  form.append("title", payload.title);
  form.append("description", payload.description ?? "");
  form.append("brand", "Brand A");
  form.append("file", payload.file);
  const { data } = await api.post<Memo>("/memos", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function deleteMemo(docId: string): Promise<void> {
  await api.delete(`/memos/${docId}`);
}

// --- Shared group/brand key mapping (mirrors backend/app/group_keys.py) ---

export const GROUPS: { key: string; label: string }[] = [
  { key: "group1", label: "Group 1" },
  { key: "group2", label: "Group 2" },
  { key: "group3", label: "Group 3" },
  { key: "global_reliance", label: "Global Reliance" },
];

export function hiddenGroupKey(groupKey: string, brand: Brand): string {
  return brand === "Brand B" ? `brandb_${groupKey}` : groupKey;
}

// --- Daily Report ---

export async function downloadDailyReport(params: { branch: string; date: string; brand: Brand }): Promise<void> {
  const { data } = await api.get("/reports/daily", {
    params,
    responseType: "blob",
  });
  const safeBranch = params.branch.replace(/\s+/g, "_").replace(/\//g, "-");
  const filename = `DailyReport_${safeBranch}_${params.date}_${params.brand.replace(" ", "")}.xlsx`;
  const url = URL.createObjectURL(data as Blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export interface ReconciliationItem {
  type: string;
  rms_sum: number;
  ors_count: number;
  match: boolean;
}

export interface ReconciliationStatus {
  checked: boolean;
  reachable: boolean | null;
  items: ReconciliationItem[];
  has_mismatch: boolean;
}

export async function getReconciliationStatus(params: {
  branch: string;
  date: string;
  brand: Brand;
}): Promise<ReconciliationStatus> {
  const { data } = await api.get<ReconciliationStatus>("/reports/reconciliation-status", { params });
  return data;
}

// --- Head Office ---

export interface HeadOfficeConfig {
  department: string;
  icon: string;
  transactions: string[];
  sub_categories: Record<string, string[]>;
}

export async function getHeadOfficeConfig(): Promise<HeadOfficeConfig> {
  const { data } = await api.get<HeadOfficeConfig>("/head-office/config");
  return data;
}

export async function listHeadOfficeCorporations(): Promise<string[]> {
  const { data } = await api.get<string[]>("/head-office/corporations");
  return data;
}

export interface HeadOfficeUpload {
  doc_id: string;
  corporation: string;
  department: string;
  transaction_type: string;
  uploaded_by: string;
  filename: string;
  file_url: string;
  file_size: number;
  brand?: Brand;
  timestamp: string;
}

export async function createHeadOfficeUpload(payload: {
  corporation: string;
  transaction_type: string;
  sub_category?: string;
  uploaded_by: string;
  brand: Brand;
  file: File;
}): Promise<HeadOfficeUpload> {
  const form = new FormData();
  form.append("corporation", payload.corporation);
  form.append("transaction_type", payload.transaction_type);
  if (payload.sub_category) form.append("sub_category", payload.sub_category);
  form.append("uploaded_by", payload.uploaded_by);
  form.append("brand", payload.brand);
  form.append("file", payload.file);
  const { data } = await api.post<HeadOfficeUpload>("/head-office/uploads", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export interface HeadOfficeUploadsPage {
  page_size: number;
  next_cursor?: string;
  has_more: boolean;
  items: HeadOfficeUpload[];
}

export async function listHeadOfficeDepartments(): Promise<string[]> {
  const { data } = await api.get<string[]>("/head-office/departments");
  return data;
}

export interface HeadOfficeDepartmentConfig {
  [department: string]: { transactions: string[] };
}

export async function listHeadOfficeDepartmentConfig(): Promise<HeadOfficeDepartmentConfig> {
  const { data } = await api.get<HeadOfficeDepartmentConfig>("/head-office/department-config");
  return data;
}

export async function listHeadOfficeUploads(params: {
  department?: string;
  transaction_type?: string;
  brand?: Brand;
  search?: string;
  cursor?: string;
  page_size?: number;
}): Promise<HeadOfficeUploadsPage> {
  const { data } = await api.get<HeadOfficeUploadsPage>("/head-office/uploads", { params });
  return data;
}

// --- Cash Management (NDA role) ---
// The NDA account's own dedicated upload/view feature - a separate,
// smaller taxonomy than Head Office's (just "Daily Bank Statement" with a
// BDO/BPI/Union Bank sub-category), reading/writing the same
// cash_management_uploads collection the Tkinter desktop app's
// cashmanagement.py already uses.

export interface CashManagementConfig {
  transactions: string[];
  sub_categories: Record<string, string[]>;
}

export async function getCashManagementConfig(): Promise<CashManagementConfig> {
  const { data } = await api.get<CashManagementConfig>("/cash-management/config");
  return data;
}

export async function listCashManagementCorporations(): Promise<string[]> {
  const { data } = await api.get<string[]>("/cash-management/corporations");
  return data;
}

export interface CashManagementUpload {
  doc_id: string;
  corporation: string;
  transaction_type: string;
  uploaded_by: string;
  file_name: string;
  file_url: string;
  file_size: number;
  upload_date: string;
  timestamp: string;
}

export async function createCashManagementUpload(payload: {
  corporation: string;
  transaction_type: string;
  sub_category?: string;
  uploaded_by: string;
  file: File;
}): Promise<CashManagementUpload> {
  const form = new FormData();
  form.append("corporation", payload.corporation);
  form.append("transaction_type", payload.transaction_type);
  if (payload.sub_category) form.append("sub_category", payload.sub_category);
  form.append("uploaded_by", payload.uploaded_by);
  form.append("file", payload.file);
  const { data } = await api.post<CashManagementUpload>("/cash-management/uploads", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export interface CashManagementUploadsPage {
  page_size: number;
  next_cursor?: string;
  has_more: boolean;
  items: CashManagementUpload[];
}

export async function listCashManagementUploads(params: {
  corporation?: string;
  transaction_type?: string;
  start_date?: string;
  end_date?: string;
  search?: string;
  cursor?: string;
  page_size?: number;
}): Promise<CashManagementUploadsPage> {
  const { data } = await api.get<CashManagementUploadsPage>("/cash-management/uploads", { params });
  return data;
}

export async function deleteCashManagementUpload(docId: string): Promise<void> {
  await api.delete(`/cash-management/uploads/${docId}`);
}

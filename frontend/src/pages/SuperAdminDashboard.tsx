import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { useTabParam } from "../lib/useTabParam";
import { useCursorPagination } from "../lib/cursorPagination";
import { formatManilaDateTime } from "../lib/date";
import { BranchActivityPanel } from "../components/BranchActivityPanel";
import { Dialog, ConfirmDialog } from "../components/Dialog";
import { PasswordInput } from "../components/PasswordInput";
import { Sidebar, type SidebarNavItem } from "../components/Sidebar";
import { AboutUsButton } from "../components/AboutUsButton";
import { SiteThemePicker } from "../components/SiteThemePicker";
import { ActivityIcon, AuditIcon, BuildingIcon, PlusIcon, SearchIcon, TagIcon, UsersIcon } from "../components/icons";
import {
  Badge,
  Button,
  Card,
  CursorPagination,
  EmptyState,
  Field,
  Modal,
  PageHeader,
  TableSkeleton,
  inputClass,
} from "../components/ui";
import {
  AUDIT_ACTIONS,
  formatAuditDetails,
  GROUPS,
  hiddenGroupKey,
  listAdmins,
  createAdmin,
  updateAdmin,
  deleteAdmin,
  listAllTransactionTypes,
  createTransactionType,
  updateTransactionType,
  unhideAllTransactionTypes,
  listAllBranches,
  setBranchVisibility,
  unhideAllBranches,
  getAuditLog,
  getBspSettings,
  setBspHideUnregistered,
  type AdminAccount,
  type Brand,
  type TransactionType,
  type BranchRecord,
  type AuditPage,
} from "../lib/api";

type Tab = "accounts" | "types" | "branches" | "activity" | "audit";

export function SuperAdminDashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useTabParam<Tab>("accounts");

  async function handleLogout() {
    await signOut();
    navigate("/login");
  }

  const navItems: SidebarNavItem<Tab>[] = [
    { key: "accounts", label: "Admin Accounts", icon: <UsersIcon /> },
    { key: "types", label: "Transaction Types", icon: <TagIcon /> },
    { key: "branches", label: "Branches", icon: <BuildingIcon /> },
    { key: "activity", label: "Branch Activity", icon: <ActivityIcon /> },
    { key: "audit", label: "Audit Trail", icon: <AuditIcon /> },
  ];

  return (
    <div className="min-h-dvh md:h-dvh md:overflow-hidden bg-slate-50 flex flex-col md:flex-row">
      <Sidebar
        roleLabel="Super Admin"
        subtitle={<>{user?.username}</>}
        footerExtra={
          <>
            <SiteThemePicker />
            <AboutUsButton />
          </>
        }
        items={navItems}
        active={tab}
        onChange={setTab}
        onLogout={handleLogout}
      />

      <main className="flex-1 min-w-0 p-4 sm:p-6 xl:p-8 md:overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-5">
          {tab === "accounts" && <AccountsTab />}
          {tab === "types" && <TransactionTypesTab />}
          {tab === "branches" && <BranchesTab />}
          {tab === "activity" && <BranchActivityPanel />}
          {tab === "audit" && <AuditTab />}
        </div>
      </main>
    </div>
  );
}

// --- Shared small UI bits ---

function Toggle({
  checked,
  onChange,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      disabled={disabled}
      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors disabled:opacity-50 ${
        checked ? "bg-red-600" : "bg-slate-300"
      }`}
    >
      <span
        className="inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform"
        style={{ transform: checked ? "translateX(18px)" : "translateX(2px)" }}
      />
    </button>
  );
}

function VisibilityGridModal({
  title,
  hiddenGroups,
  onSave,
  onClose,
}: {
  title: string;
  hiddenGroups: string[];
  onSave: (next: string[]) => void;
  onClose: () => void;
}) {
  const [hidden, setHidden] = useState<Set<string>>(new Set(hiddenGroups));

  function toggle(key: string) {
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  return (
    <Modal onClose={onClose} wide>
      <div className="p-6">
        <h3 className="text-base font-bold text-slate-900 mb-1">{title}</h3>
        <p className="text-sm text-slate-500 mb-4">Check a cell to make it visible to that group/brand.</p>

        <table className="w-full text-sm mb-5">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-200">
              <th className="py-2 font-semibold">Group</th>
              <th className="py-2 text-center font-semibold">Brand A</th>
              <th className="py-2 text-center font-semibold">Brand B</th>
            </tr>
          </thead>
          <tbody>
            {GROUPS.map((g) => (
              <tr key={g.key} className="border-b border-slate-100 last:border-0">
                <td className="py-2.5 text-slate-900">{g.label}</td>
                {(["Brand A", "Brand B"] as Brand[]).map((brand) => {
                  const key = hiddenGroupKey(g.key, brand);
                  const visible = !hidden.has(key);
                  return (
                    <td key={brand} className="py-2.5 text-center">
                      <input
                        type="checkbox"
                        checked={visible}
                        onChange={() => toggle(key)}
                        className="w-4 h-4 accent-red-600"
                      />
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>

        <div className="flex gap-2">
          <Button variant="secondary" onClick={onClose} className="flex-1 justify-center">
            Cancel
          </Button>
          <Button onClick={() => onSave(Array.from(hidden))} className="flex-1 justify-center">
            Save
          </Button>
        </div>
      </div>
    </Modal>
  );
}

// --- Accounts ---

function AccountsTab() {
  const [admins, setAdmins] = useState<AdminAccount[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<AdminAccount | null>(null);
  const [deleting, setDeleting] = useState<AdminAccount | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  function reload() {
    listAdmins()
      .then(setAdmins)
      .catch(() => setError("Could not load admin accounts"));
  }

  useEffect(reload, []);

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteAdmin(deleting.doc_id);
      setDeleting(null);
      reload();
      setDialog({ kind: "success", title: "Deleted", message: `Removed admin '${deleting.username}'.` });
    } catch {
      setDeleting(null);
      setDialog({ kind: "error", title: "Delete Failed", message: "Could not delete this admin account." });
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {deleting && (
        <ConfirmDialog
          title="Delete Admin Account"
          message={`Remove '${deleting.username}'? This cannot be undone.`}
          onConfirm={handleDelete}
          onCancel={() => setDeleting(null)}
        />
      )}
      {formOpen && (
        <AdminFormModal
          admin={editing}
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
        title="Admin Accounts"
        description="Group-scoped administrators and supervisors"
        actions={
          <Button
            icon={<PlusIcon className="w-4 h-4" />}
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            New Admin
          </Button>
        }
      />

      <Card>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(admins || !error) && (
          <div className="table-fit">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 font-semibold">Full Name</th>
                  <th className="py-2 font-semibold">Username</th>
                  <th className="py-2 font-semibold">Group</th>
                  <th className="py-2 font-semibold">Brand</th>
                  <th className="py-2"></th>
                </tr>
              </thead>
              <tbody>
                {!admins && <TableSkeleton columns={5} />}
                {admins?.map((a) => (
                  <tr key={a.doc_id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60 transition-colors">
                    <td data-label="Full Name" className="py-2.5 text-slate-900 font-medium">
                      {a.display_name ?? <span className="text-amber-600">No name set</span>}
                    </td>
                    <td data-label="Username" className="py-2.5 text-slate-600">{a.username}</td>
                    <td data-label="Group" className="py-2.5 text-slate-600">
                      {a.role === "supervisor" ? (
                        <span className="text-indigo-600 font-medium">All groups</span>
                      ) : (
                        a.group ?? "—"
                      )}
                    </td>
                    <td data-label="Brand" className="py-2.5">
                      {a.role === "supervisor" ? (
                        <Badge tone="indigo">Both (Supervisor)</Badge>
                      ) : (
                        <Badge tone="red">{a.brand}</Badge>
                      )}
                    </td>
                    <td className="py-2.5 text-right space-x-3">
                      <button
                        onClick={() => {
                          setEditing(a);
                          setFormOpen(true);
                        }}
                        className="text-xs font-semibold text-slate-600 hover:underline"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => setDeleting(a)}
                        className="text-xs font-semibold text-red-500 hover:underline"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
                {admins?.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-4 text-center text-slate-400">
                      No admin accounts yet
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

function AdminFormModal({
  admin,
  onClose,
  onSaved,
}: {
  admin: AdminAccount | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const isEdit = !!admin;
  const [username, setUsername] = useState(admin?.username ?? "");
  const [displayName, setDisplayName] = useState(admin?.display_name ?? "");
  const [password, setPassword] = useState("");
  const [group, setGroup] = useState(admin?.group ?? GROUPS[0].label);
  const [brand, setBrand] = useState<string>(admin?.brand ?? "Brand A");
  const [role, setRole] = useState<string>(admin?.role ?? "");
  const isSupervisor = role === "supervisor";
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!displayName.trim()) {
      setError("Full name is required - it's what shows up in the Audit Trail.");
      return;
    }
    if (!username.trim()) {
      setError("Username is required.");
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
        await updateAdmin(admin!.doc_id, {
          username: username.trim(),
          display_name: displayName.trim(),
          group,
          brand,
          role,
          ...(password.trim() ? { password: password.trim() } : {}),
        });
      } else {
        await createAdmin({
          username: username.trim(),
          password: password.trim(),
          display_name: displayName.trim(),
          group,
          brand,
          role,
        });
      }
      onSaved();
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Could not save this admin account.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal onClose={onClose}>
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        <h3 className="text-base font-bold text-slate-900">{isEdit ? "Edit Admin" : "New Admin"}</h3>
        {error && <p className="text-sm text-red-600">{error}</p>}

        <Field label="Full Name" hint={<span className="text-red-500">*</span>}>
          <input
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="e.g. Juan Dela Cruz"
            className={inputClass}
          />
        </Field>
        <Field label="Username" hint={<span className="text-red-500">*</span>}>
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="e.g. jdelacruz"
            className={inputClass}
          />
        </Field>
        <Field label="Password" hint={isEdit && <span className="text-slate-400 font-normal">(leave blank to keep current)</span>}>
          <PasswordInput value={password} onChange={setPassword} autoComplete="new-password" />
        </Field>

        <label className="flex items-center gap-2.5 text-sm text-slate-700 select-none cursor-pointer bg-slate-50 rounded-xl px-3.5 py-2.5">
          <input
            type="checkbox"
            checked={isSupervisor}
            onChange={(e) => setRole(e.target.checked ? "supervisor" : "")}
            className="w-4 h-4 accent-red-600 shrink-0"
          />
          <span>
            <span className="font-medium">Supervisor</span>
            <span className="block text-xs text-slate-400">
              Access to every group and both brands - not confined to the ones picked below
            </span>
          </span>
        </label>

        <Field label="Group" hint={isSupervisor && <span className="text-slate-400 font-normal">Ignored for supervisors</span>}>
          <select
            value={group}
            onChange={(e) => setGroup(e.target.value)}
            disabled={isSupervisor}
            className={`${inputClass} disabled:opacity-50 disabled:bg-slate-50`}
          >
            {GROUPS.map((g) => (
              <option key={g.key} value={g.label}>
                {g.label}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label="Brand"
          hint={
            <span className="text-slate-400 font-normal">
              {isSupervisor
                ? "Ignored for supervisors"
                : brand === "Both"
                  ? "Can switch between both brands"
                  : "Confined to this brand only"}
            </span>
          }
        >
          <select
            value={brand}
            onChange={(e) => setBrand(e.target.value)}
            disabled={isSupervisor}
            className={`${inputClass} disabled:opacity-50 disabled:bg-slate-50`}
          >
            <option value="Brand A">Brand A</option>
            <option value="Brand B">Brand B</option>
            <option value="Both">Both</option>
          </select>
        </Field>

        <div className="flex gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose} className="flex-1 justify-center">
            Cancel
          </Button>
          <Button type="submit" loading={saving} className="flex-1 justify-center">
            {saving ? "Saving..." : "Save"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

// --- Transaction Types ---

function TransactionTypesTab() {
  const [types, setTypes] = useState<TransactionType[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [visibilityFor, setVisibilityFor] = useState<TransactionType | null>(null);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  function reload() {
    listAllTransactionTypes()
      .then(setTypes)
      .catch(() => setError("Could not load transaction types"));
  }

  useEffect(reload, []);

  async function toggleLotes(t: TransactionType) {
    try {
      await updateTransactionType(t.id, { lotes_required: !t.lotes_required });
      reload();
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update lotes requirement." });
    }
  }

  async function toggleActive(t: TransactionType) {
    try {
      await updateTransactionType(t.id, { active: !t.active });
      reload();
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update active status." });
    }
  }

  async function handleUnhideAll() {
    try {
      const res = await unhideAllTransactionTypes();
      reload();
      setDialog({ kind: "success", title: "Done", message: res.message });
    } catch {
      setDialog({ kind: "error", title: "Failed", message: "Could not unhide all transaction types." });
    }
  }

  async function saveVisibility(next: string[]) {
    if (!visibilityFor) return;
    try {
      await updateTransactionType(visibilityFor.id, { hidden_groups: next });
      setVisibilityFor(null);
      reload();
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update visibility." });
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {formOpen && (
        <NewTypeModal
          onClose={() => setFormOpen(false)}
          onSaved={() => {
            setFormOpen(false);
            reload();
          }}
        />
      )}
      {visibilityFor && (
        <VisibilityGridModal
          title={`Visibility - ${visibilityFor.name}`}
          hiddenGroups={visibilityFor.hidden_groups}
          onSave={saveVisibility}
          onClose={() => setVisibilityFor(null)}
        />
      )}

      <PageHeader
        title="Transaction Types"
        actions={
          <>
            <Button variant="secondary" onClick={handleUnhideAll}>
              Unhide All
            </Button>
            <Button icon={<PlusIcon className="w-4 h-4" />} onClick={() => setFormOpen(true)}>
              New Type
            </Button>
          </>
        }
      />

      <Card>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(types || !error) && (
          <div className="table-fit">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 font-semibold">Name</th>
                  <th className="py-2 text-center font-semibold">Lotes Required</th>
                  <th className="py-2 text-center font-semibold">Active</th>
                  <th className="py-2"></th>
                </tr>
              </thead>
              <tbody>
                {!types && <TableSkeleton columns={4} />}
                {types?.map((t) => (
                  <tr key={t.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60 transition-colors">
                    <td data-label="Name" className="py-2.5 text-slate-900 font-medium">{t.name}</td>
                    <td data-label="Lotes Required" className="py-2.5 text-center">
                      <Toggle checked={t.lotes_required} onChange={() => toggleLotes(t)} />
                    </td>
                    <td data-label="Active" className="py-2.5 text-center">
                      <Toggle checked={t.active} onChange={() => toggleActive(t)} />
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => setVisibilityFor(t)}
                        className="text-xs font-semibold text-slate-600 hover:underline"
                      >
                        Edit Visibility
                      </button>
                    </td>
                  </tr>
                ))}
                {types?.length === 0 && (
                  <tr>
                    <td colSpan={4} className="py-4 text-center text-slate-400">
                      No transaction types yet
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

function NewTypeModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [name, setName] = useState("");
  const [lotesRequired, setLotesRequired] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setError("Name is required.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await createTransactionType({ name: name.trim(), lotes_required: lotesRequired });
      onSaved();
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Could not create this transaction type.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal onClose={onClose}>
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        <h3 className="text-base font-bold text-slate-900">New Transaction Type</h3>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <Field label="Name">
          <input value={name} onChange={(e) => setName(e.target.value)} className={inputClass} />
        </Field>
        <label className="flex items-center gap-2 text-sm text-slate-600 select-none cursor-pointer">
          <input
            type="checkbox"
            checked={lotesRequired}
            onChange={(e) => setLotesRequired(e.target.checked)}
            className="w-4 h-4 accent-red-600"
          />
          Requires Lotes field
        </label>
        <div className="flex gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose} className="flex-1 justify-center">
            Cancel
          </Button>
          <Button type="submit" loading={saving} className="flex-1 justify-center">
            {saving ? "Saving..." : "Create"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

// --- Branches ---

function BranchesTab() {
  const [branches, setBranches] = useState<BranchRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [visibilityFor, setVisibilityFor] = useState<BranchRecord | null>(null);
  const [hideUnregistered, setHideUnregistered] = useState<boolean | null>(null);
  const [savingBsp, setSavingBsp] = useState(false);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  function reload() {
    listAllBranches()
      .then(setBranches)
      .catch(() => setError("Could not load branches"));
  }

  useEffect(reload, []);
  useEffect(() => {
    getBspSettings()
      .then((res) => setHideUnregistered(res.hide_unregistered_branches))
      .catch(() => {});
  }, []);

  async function toggleHideUnregistered() {
    if (hideUnregistered === null) return;
    const next = !hideUnregistered;
    setSavingBsp(true);
    try {
      await setBspHideUnregistered(next);
      setHideUnregistered(next);
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update the BSP mode setting." });
    } finally {
      setSavingBsp(false);
    }
  }

  const filtered = useMemo(() => {
    if (!branches) return [];
    const q = search.trim().toLowerCase();
    if (!q) return branches;
    return branches.filter(
      (b) => b.branch.toLowerCase().includes(q) || b.corporations.some((c) => c.toLowerCase().includes(q))
    );
  }, [branches, search]);

  async function handleUnhideAll() {
    try {
      const res = await unhideAllBranches();
      reload();
      setDialog({ kind: "success", title: "Done", message: res.message });
    } catch {
      setDialog({ kind: "error", title: "Failed", message: "Could not unhide all branches." });
    }
  }

  async function saveVisibility(next: string[]) {
    if (!visibilityFor) return;
    try {
      await setBranchVisibility(visibilityFor.branch, next);
      setVisibilityFor(null);
      reload();
    } catch {
      setDialog({ kind: "error", title: "Update Failed", message: "Could not update branch visibility." });
    }
  }

  return (
    <div className="space-y-5">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {visibilityFor && (
        <VisibilityGridModal
          title={`Visibility - ${visibilityFor.branch}`}
          hiddenGroups={visibilityFor.hidden_groups}
          onSave={saveVisibility}
          onClose={() => setVisibilityFor(null)}
        />
      )}

      <PageHeader
        title="Branches"
        actions={
          <Button variant="secondary" onClick={handleUnhideAll}>
            Unhide All
          </Button>
        }
      />

      <Card className="flex items-center justify-between gap-4">
        <div>
          <p className="text-sm font-semibold text-slate-900">BSP Mode - Hide Unregistered Branches</p>
          <p className="text-xs text-slate-500 mt-0.5">
            When on, branches an admin has tagged "Not Registered" (in Branch Accounts) are hidden from every
            Brand B dropdown and view. Brand A is never affected.
          </p>
        </div>
        {hideUnregistered !== null && (
          <Toggle checked={hideUnregistered} onChange={toggleHideUnregistered} disabled={savingBsp} />
        )}
      </Card>

      <div className="relative">
        <SearchIcon className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search branch or corporation..."
          className={`${inputClass} pl-10`}
        />
      </div>

      <Card>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {(branches || !error) && (
          <>
            <div className="table-fit">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2 font-semibold">Branch</th>
                    <th className="py-2 font-semibold">Corporations</th>
                    <th className="py-2"></th>
                  </tr>
                </thead>
                <tbody>
                  {!branches && <TableSkeleton columns={3} />}
                  {branches && filtered.slice(0, 200).map((b) => (
                    <tr key={b.branch} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60 transition-colors">
                      <td data-label="Branch" className="py-2.5 text-slate-900 font-medium">
                        {b.branch}
                        {!b.registered && (
                          <span className="ml-2 text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-amber-100 text-amber-700">
                            Not Registered
                          </span>
                        )}
                      </td>
                      <td data-label="Corporations" className="py-2.5 text-slate-600">{b.corporations.join(", ") || "—"}</td>
                      <td className="py-2.5 text-right">
                        <button
                          onClick={() => setVisibilityFor(b)}
                          className="text-xs font-semibold text-slate-600 hover:underline"
                        >
                          Edit Visibility
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {branches && filtered.length === 0 && (
              <EmptyState icon={<BuildingIcon className="w-5 h-5 text-slate-400" />} title="No branches found" />
            )}
            {branches && filtered.length > 200 && (
              <p className="text-xs text-slate-400 mt-3">
                Showing first 200 of {filtered.length} matches - narrow your search for more.
              </p>
            )}
          </>
        )}
      </Card>
    </div>
  );
}

// --- Audit Trail ---

function AuditTab() {
  const [brand, setBrand] = useState<string>("All");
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
    getAuditLog({
      brand: brand === "All" ? undefined : brand,
      action: action || undefined,
      actor: actor || undefined,
      cursor,
      page_size: 20,
    })
      .then(setData)
      .catch(() => setError("Could not load audit trail"))
      .finally(() => setLoading(false));
  }, [brand, action, actor, cursor]);

  return (
    <div className="space-y-5">
      <PageHeader title="Audit Trail" />

      <Card className="flex flex-wrap gap-3 items-end">
        <Field label="Brand">
          <select
            value={brand}
            onChange={(e) => setBrand(e.target.value)}
            className={`${inputClass} py-1.5`}
          >
            <option value="All">All Brands</option>
            <option value="Brand A">Brand A</option>
            <option value="Brand B">Brand B</option>
          </select>
        </Field>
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
            <div className="table-fit table-fit-wide">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2 font-semibold">Time</th>
                    <th className="py-2 font-semibold">Actor</th>
                    <th className="py-2 font-semibold">Action</th>
                    <th className="py-2 font-semibold">Details</th>
                    <th className="py-2 font-semibold">Brand</th>
                  </tr>
                </thead>
                <tbody>
                  {!data && <TableSkeleton columns={5} />}
                  {data?.items.map((e) => (
                    <tr key={e.doc_id} className="border-b border-slate-100 last:border-0 align-top hover:bg-slate-50/60 transition-colors">
                      <td data-label="Time" className="py-2.5 text-slate-500 whitespace-nowrap">
                        {formatManilaDateTime(e.timestamp)}
                      </td>
                      <td data-label="Actor" className="py-2.5 text-slate-900 font-medium whitespace-nowrap">
                        {e.actor_display_name ?? e.actor}
                        {e.actor_display_name && <div className="text-[11px] text-slate-400 font-normal">{e.actor}</div>}
                      </td>
                      <td data-label="Action" className="py-2.5 text-slate-600 whitespace-nowrap">{e.action}</td>
                      <td data-label="Details" className="py-2.5 text-slate-500 max-w-xs break-words">
                        {formatAuditDetails(e.details)}
                      </td>
                      <td data-label="Brand" className="py-2.5 text-slate-500">{e.brand ?? "—"}</td>
                    </tr>
                  ))}
                  {data?.items.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-4 text-center text-slate-400">
                        No audit entries found
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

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

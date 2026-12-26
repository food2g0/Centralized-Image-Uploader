import { useEffect, useState, type FormEvent } from "react";
import {
  createBranchAccount,
  deleteBranchAccount,
  listBranchAccounts,
  listClosedBranches,
  listScopedCorporations,
  listUnregisteredBranches,
  setBranchClosed,
  setBranchRegistered,
  updateBranchAccount,
  type BranchAccount,
} from "../../lib/api";
import { ActionMenu, type ActionMenuItem } from "../ActionMenu";
import { PAGE_X, PageBand, PageTop, SearchInput } from "../branch/pageParts";
import { ListError, ListFooter, ListPanel, RecordTable, medium, narrow, notWide, wide } from "../branch/recordList";
import { ConfirmDialog, Dialog } from "../Dialog";
import { PlusIcon, UsersIcon } from "../icons";
import { PasswordInput } from "../PasswordInput";
import { Badge, Button, EmptyState, Field, Modal, Pagination, inputClass } from "../ui";

const PAGE_SIZE = 20;

export function BranchAccounts() {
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

  const actionsFor = (a: BranchAccount): ActionMenuItem[] => [
    {
      label: a.disabled ? "Enable login" : "Disable login",
      onClick: () => toggleDisabled(a),
      disabled: togglingId === a.doc_id,
    },
    closedBranches?.has(a.branch)
      ? {
          label: "Reopen branch",
          onClick: () => reopenBranch(a.branch),
          disabled: togglingClosed === a.branch,
        }
      : {
          label: "Close branch",
          onClick: () => setClosingBranch(a),
          disabled: togglingClosed === a.branch,
        },
    {
      label: unregisteredBranches?.has(a.branch) ? "Mark registered" : "Mark not registered",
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
  ];

  const totalPages = Math.max(1, Math.ceil(visibleAccounts.length / PAGE_SIZE));
  const shown = visibleAccounts.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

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

  const status = (a: BranchAccount) => (
    <span className="flex flex-wrap gap-1.5">
      <Badge tone={a.disabled ? "red" : "green"}>{a.disabled ? "Disabled" : "Active"}</Badge>
      {closedBranches?.has(a.branch) && <Badge tone="slate">Closed</Badge>}
      {unregisteredBranches?.has(a.branch) && <Badge tone="amber">Not registered</Badge>}
    </span>
  );

  return (
    <div className="pb-8">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      {deleting && (
        <ConfirmDialog
          title="Delete Branch Account"
          message={`Permanently remove the login for '${deleting.username}' (${deleting.branch})? This cannot be undone - to keep the record but block login, use Disable login instead.`}
          onConfirm={handleDelete}
          onCancel={() => setDeleting(null)}
        />
      )}
      {closingBranch && (
        <ConfirmDialog
          title="Close Branch"
          message={`Mark "${closingBranch.branch}" as closed? It stops showing up in Branch Activity (and its "no upload" alerts). Its past uploads stay viewable in Uploads, and this login keeps working - closing is just a reporting tag, not the same as Disable login.`}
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

      <PageBand>
        <PageTop
          title="Branch Accounts"
          actions={
            <Button
              icon={<PlusIcon className="w-4 h-4" />}
              className="h-11 dense:h-9 w-full sm:w-auto"
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              New branch account
            </Button>
          }
        />
        {/* The whole list is already loaded, so this searches as you type. */}
        <div className={`${PAGE_X} py-4 dense:py-3 border-t border-slate-200`}>
          <SearchInput value={search} onChange={setSearch} placeholder="Search branch, username or corporation" />
        </div>
      </PageBand>

      <div className={PAGE_X}>
        <ListPanel>
          {error ? (
            <ListError>{error}</ListError>
          ) : (
            <>
              <RecordTable
                waiting={!accounts}
                busy={false}
                head={
                  <>
                    <th className="@min-[560px]:w-[45%] @min-[900px]:w-[24%]">Branch</th>
                    <th className={wide}>Corporation</th>
                    <th className={`${wide} w-[15%]`}>Username</th>
                    <th className={`${medium} @min-[900px]:w-72`}>Status</th>
                    <th className="w-14">
                      <span className="sr-only">Actions</span>
                    </th>
                  </>
                }
              >
                {shown.map((a) => (
                  <tr key={a.doc_id} className="border-t border-slate-100">
                    <td>
                      <span className="block font-medium break-words">{a.branch}</span>
                      <span className={`block mt-0.5 text-[13px] text-slate-600 break-words ${notWide}`}>{a.username}</span>
                      <span className={`block mt-0.5 text-xs text-slate-500 break-words ${notWide}`}>
                        {a.corporations}
                      </span>
                      <div className={`mt-1.5 ${narrow}`}>{status(a)}</div>
                    </td>
                    <td className={`text-slate-600 break-words ${wide}`}>{a.corporations}</td>
                    <td className={`text-slate-600 break-words ${wide}`}>{a.username}</td>
                    <td className={medium}>{status(a)}</td>
                    <td className="py-1.5! text-right">
                      <ActionMenu items={actionsFor(a)} />
                    </td>
                  </tr>
                ))}
              </RecordTable>
              {accounts && visibleAccounts.length === 0 && (
                <EmptyState
                  icon={<UsersIcon className="w-5 h-5 text-slate-500" />}
                  title={accounts.length === 0 ? "No branch accounts yet" : "No accounts match your search"}
                />
              )}
              {accounts && (
                <ListFooter>
                  <Pagination
                    page={page}
                    totalPages={totalPages}
                    onChange={setPage}
                    summary={`Showing ${(page - 1) * PAGE_SIZE + 1} to ${Math.min(
                      page * PAGE_SIZE,
                      visibleAccounts.length
                    )} of ${visibleAccounts.length}`}
                  />
                </ListFooter>
              )}
            </>
          )}
        </ListPanel>
      </div>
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

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!branch.trim() || !corporation.trim() || (isEdit && !username.trim())) {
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
        <h3 className="text-base font-semibold text-slate-900">{isEdit ? "Edit Branch Account" : "New Branch Account"}</h3>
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
        {isEdit ? (
          <Field label="Username">
            <input value={username} onChange={(e) => setUsername(e.target.value)} className={inputClass} />
          </Field>
        ) : (
          <Field label="Username" hint={<span className="text-slate-400 font-normal">(auto-assigned, next in series)</span>}>
            <p className="text-sm text-slate-500 italic">Will be generated automatically on save.</p>
          </Field>
        )}
        <Field label="Password" hint={isEdit && <span className="text-slate-400 font-normal">(leave blank to keep current)</span>}>
          <PasswordInput value={password} onChange={setPassword} autoComplete="new-password" />
        </Field>

        <div className="flex gap-2 pt-2">
          <Button type="submit" loading={saving} className="flex-1 justify-center">
            {saving ? "Saving..." : "Save"}
          </Button>
          <Button type="button" variant="outline" onClick={onClose} className="flex-1 justify-center">
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  );
}

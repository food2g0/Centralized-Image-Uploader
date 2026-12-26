import { useEffect, useLayoutEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { useTabParam } from "../lib/useTabParam";
import { getPendingDeleteRequestCount, getUnreadMemoCount, markMemosRead, type Brand } from "../lib/api";
import { AuditTrail } from "../components/admin/AuditTrail";
import { BranchAccounts } from "../components/admin/BranchAccounts";
import { BranchActivity } from "../components/admin/BranchActivity";
import { HeadOfficeUploads } from "../components/admin/HeadOfficeUploads";
import { BranchSidebar, type BranchNavItem } from "../components/branch/BranchSidebar";
import { MemosPanel } from "../components/MemosPanel";
import { BranchUploads } from "../components/uploads/BranchUploads";
import { DeletedRecords } from "../components/uploads/DeletedRecords";
import { DeleteRequests } from "../components/uploads/DeleteRequests";
import {
  ActivityIcon,
  AlertIcon,
  AuditIcon,
  BuildingIcon,
  DocumentsIcon,
  MemoIcon,
  TrashIcon,
  UsersIcon,
} from "../components/icons";

type Tab = "uploads" | "deleteRequests" | "deletedUploads" | "memos" | "headoffice" | "activity" | "accounts" | "audit";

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

  useLayoutEffect(() => {
    document.documentElement.classList.add("branch-ui", "dense-ui");
    return () => document.documentElement.classList.remove("branch-ui", "dense-ui");
  }, []);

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

  const navItems: BranchNavItem<Tab>[] = [
    { key: "uploads", label: "Branch Uploads", icon: <DocumentsIcon /> },
    { key: "deleteRequests", label: "Delete Requests", icon: <TrashIcon />, count: pendingDeleteRequests },
    { key: "deletedUploads", label: "Deleted Records", icon: <AlertIcon /> },
    { key: "memos", label: "Memos", icon: <MemoIcon />, count: unreadMemos, divider: true },
    { key: "headoffice", label: "Head Office", icon: <BuildingIcon /> },
    { key: "activity", label: "Branch Activity", icon: <ActivityIcon />, divider: true },
    { key: "accounts", label: "Branch Accounts", icon: <UsersIcon /> },
    { key: "audit", label: "Audit Trail", icon: <AuditIcon /> },
  ];

  return (
    <div className="min-h-dvh md:h-dvh md:overflow-hidden flex flex-col md:flex-row bg-slate-50 text-slate-900">
      <BranchSidebar
        title={user?.display_name ?? user?.username ?? ""}
        subtitle={[user?.user_type === "supervisor" ? "Supervisor" : "Admin", user?.group].filter(Boolean).join(", ")}
        brand={brand}
        brands={allowedBrands}
        onBrandChange={setBrand}
        items={navItems}
        active={tab}
        onChange={handleTabChange}
        onLogout={handleLogout}
        itDesk={false}
      />

      <main className="flex-1 min-w-0 md:overflow-y-auto">
        {tab === "uploads" && <BranchUploads brand={brand} />}
        {tab === "deleteRequests" && <DeleteRequests brand={brand} onDecided={refreshPendingDeleteCount} />}
        {tab === "deletedUploads" && <DeletedRecords brand={brand} />}
        {tab === "memos" && <MemosPanel canManage brand={brand} />}
        {tab === "headoffice" && <HeadOfficeUploads brand={brand} />}
        {tab === "activity" && <BranchActivity brand={brand} />}
        {tab === "accounts" && <BranchAccounts />}
        {tab === "audit" && <AuditTrail brand={brand} />}
      </main>
    </div>
  );
}

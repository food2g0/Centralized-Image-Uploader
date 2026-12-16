import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { BranchDashboard } from "./BranchDashboard";
import { AdminDashboard } from "./AdminDashboard";
import { SuperAdminDashboard } from "./SuperAdminDashboard";
import { HeadOfficeDashboard } from "./HeadOfficeDashboard";
import { NdaDashboard } from "./NdaDashboard";
import { Button, Card } from "../components/ui";
import { LogoutIcon } from "../components/icons";

// Routes by role.
export function Dashboard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await signOut();
    navigate("/login");
  }

  if (user?.user_type === "branch") {
    return <BranchDashboard />;
  }
  if (user?.user_type === "admin" || user?.user_type === "supervisor") {
    return <AdminDashboard />;
  }
  if (user?.user_type === "super_admin") {
    return <SuperAdminDashboard />;
  }
  if (user?.user_type === "head_office") {
    return <HeadOfficeDashboard />;
  }
  if (user?.user_type === "nda") {
    return <NdaDashboard />;
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-gradient-to-r from-slate-900 to-slate-950 text-white px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <img src="/rms-logo.png" alt="" className="w-8 h-8 rounded-lg" />
          <h1 className="text-base font-bold">Record Management System</h1>
        </div>
        <Button variant="danger" size="sm" icon={<LogoutIcon className="w-3.5 h-3.5" />} onClick={handleLogout}>
          Logout
        </Button>
      </header>

      <main className="max-w-3xl mx-auto p-6">
        <Card>
          <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-3">
            Signed in as
          </h2>
          <dl className="grid grid-cols-2 gap-y-2 text-sm">
            <dt className="text-slate-500">Username</dt>
            <dd className="text-slate-900 font-medium">{user?.username}</dd>
            <dt className="text-slate-500">Role</dt>
            <dd className="text-slate-900 font-medium">{user?.user_type}</dd>
          </dl>
          <p className="text-sm text-slate-500 mt-4">
            This role's dashboard hasn't been migrated to the web app yet.
          </p>
        </Card>
      </main>
    </div>
  );
}

import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { ShieldIcon, StackIcon, UsersIcon } from "../components/icons";
import { PasswordInput } from "../components/PasswordInput";
import { inputClass } from "../components/ui";

export function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const { signIn } = useAuth();
  const navigate = useNavigate();

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await signIn(username, password, remember);
      navigate("/dashboard");
    } catch {
      setError("Invalid username or password");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Brand panel - hidden on small screens */}
      <div className="hidden lg:flex lg:w-[44%] relative bg-[#001427] text-white flex-col justify-between p-12 overflow-hidden">
        <div className="relative flex items-center gap-3">
          <img src="/rms-logo.png" alt="RMS" className="w-11 h-11 rounded-xl shadow-lg" />
          <div>
            <p className="font-semibold leading-tight">Record Management System</p>
            <p className="text-xs text-slate-400">Pawnshop transaction records, centralized</p>
          </div>
        </div>

        <div className="relative space-y-7">
          <h2 className="text-3xl font-semibold leading-tight">
            Every branch,
            <br />
            one source of truth.
          </h2>
          <ul className="space-y-4">
            <li className="flex items-center gap-3 text-sm text-slate-300">
              <span className="w-9 h-9 rounded-xl bg-white/10 flex items-center justify-center shrink-0">
                <StackIcon className="w-4 h-4" />
              </span>
              Track transaction images across every brand
            </li>
            <li className="flex items-center gap-3 text-sm text-slate-300">
              <span className="w-9 h-9 rounded-xl bg-white/10 flex items-center justify-center shrink-0">
                <UsersIcon className="w-4 h-4" />
              </span>
              Branch, admin, and super admin access in one place
            </li>
            <li className="flex items-center gap-3 text-sm text-slate-300">
              <span className="w-9 h-9 rounded-xl bg-white/10 flex items-center justify-center shrink-0">
                <ShieldIcon className="w-4 h-4" />
              </span>
              Every action audit-logged for compliance
            </li>
          </ul>
        </div>

        <p className="relative text-xs text-slate-500">&copy; {new Date().getFullYear()} Paolo Somido</p>
      </div>

      {/* Form panel */}
      <div className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="w-full max-w-sm">
          <div className="flex flex-col items-center mb-8 lg:hidden">
            <img src="/rms-logo.png" alt="RMS" className="w-14 h-14 rounded-2xl mb-3 shadow-lg" />
            <h1 className="text-lg font-semibold text-slate-900">Record Management System</h1>
          </div>

          <div className="mb-6">
            <h2 className="text-2xl font-semibold text-slate-900">Welcome back</h2>
            <p className="text-sm text-slate-500 mt-1">Sign in to continue to your dashboard</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="bg-red-50 border border-red-200 text-red-600 text-sm rounded-xl px-3.5 py-2.5">
                {error}
              </div>
            )}

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Username</label>
              <input
                className={inputClass}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoFocus
                autoComplete="username"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Password</label>
              <PasswordInput value={password} onChange={setPassword} autoComplete="current-password" />
            </div>

            <label className="flex items-center gap-2 text-sm text-slate-600 select-none cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
                className="w-4 h-4 rounded border-slate-300 text-red-600 focus:ring-red-500 accent-red-600"
              />
              Remember me
            </label>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white font-semibold rounded-xl py-3 transition-colors shadow-sm"
            >
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

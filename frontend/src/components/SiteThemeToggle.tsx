import { useEffect, useState } from "react";
import { getSiteTheme, setSiteTheme, type SiteThemeName } from "../lib/api";

// Super Admin-only control (see Sidebar's footerExtra) - flips the
// site-wide seasonal theme for every user. Applies instantly in this same
// browser too (toggling the <html> class directly) rather than waiting
// for SiteTheme's own poll, so the admin sees the effect of their own change.
export function SiteThemeToggle() {
  const [theme, setTheme] = useState<SiteThemeName | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    getSiteTheme()
      .then(setTheme)
      .catch(() => {});
  }, []);

  async function toggle() {
    const next: SiteThemeName = theme === "christmas" ? "none" : "christmas";
    setSaving(true);
    try {
      await setSiteTheme(next);
      setTheme(next);
      document.documentElement.classList.toggle("christmas", next === "christmas");
    } catch {
      // leave theme state as-is on failure - the toggle just won't flip
    } finally {
      setSaving(false);
    }
  }

  if (theme === null) return null;
  const on = theme === "christmas";

  return (
    <button
      onClick={toggle}
      disabled={saving}
      className="w-full flex items-center justify-between gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-slate-400 hover:bg-white/5 hover:text-white transition-colors disabled:opacity-50"
    >
      <span className="flex items-center gap-2.5">
        <span className="text-base leading-none">🎄</span>
        Christmas Theme
      </span>
      <span
        className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors ${
          on ? "bg-red-600" : "bg-white/10"
        }`}
      >
        <span
          className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
            on ? "translate-x-[18px]" : "translate-x-1"
          }`}
        />
      </span>
    </button>
  );
}

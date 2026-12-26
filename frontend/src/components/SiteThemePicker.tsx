import { useEffect, useState } from "react";
import { getSiteTheme, setSiteTheme, type SiteThemeName } from "../lib/api";
import { applySiteTheme } from "../lib/useSiteTheme";

const CHOICES: { value: SiteThemeName; label: string }[] = [
  { value: "none", label: "None" },
  { value: "christmas", label: "Christmas" },
  { value: "newyear", label: "New Year" },
];

// Super Admin-only control (see Sidebar's footerExtra) - picks the seasonal
// login page for every user. Applied to this browser straight away too, so
// logging out shows the result.
export function SiteThemePicker() {
  const [theme, setTheme] = useState<SiteThemeName | null>(null);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getSiteTheme()
      .then(setTheme)
      .catch(() => {});
  }, []);

  async function choose(next: SiteThemeName) {
    if (next === theme) return;
    setSaving(true);
    setFailed(false);
    try {
      await setSiteTheme(next);
      setTheme(next);
      applySiteTheme(next);
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  }

  if (theme === null) return null;

  return (
    <fieldset disabled={saving} className="px-3 py-2 disabled:opacity-50">
      <legend className="float-left mb-2 text-sm font-medium text-slate-400">Login page theme</legend>
      <div className="clear-both flex rounded-lg bg-white/5 p-0.5">
        {CHOICES.map(({ value, label }) => (
          <label
            key={value}
            className={`relative flex-auto rounded-md px-1.5 py-1.5 text-center text-xs font-medium whitespace-nowrap cursor-pointer transition-colors has-focus-visible:outline-2 has-focus-visible:outline-white ${
              theme === value ? "bg-red-600 text-white" : "text-slate-400 hover:text-white"
            }`}
          >
            <input
              type="radio"
              name="site-theme"
              value={value}
              checked={theme === value}
              onChange={() => choose(value)}
              className="sr-only"
            />
            {label}
          </label>
        ))}
      </div>
      {failed && (
        <p role="alert" className="mt-2 text-xs text-red-300">
          Theme not changed. Try again.
        </p>
      )}
    </fieldset>
  );
}

import { useEffect } from "react";
import { getSiteTheme, type SiteThemeName } from "../lib/api";
import { applySiteTheme } from "../lib/useSiteTheme";

// Mounted once at the app root (see App.tsx). Checks the Super Admin-controlled
// site theme once on load and sets a class on <html>. Only the Login page
// decorates itself for it (see useSiteTheme); dashboards stay clean on purpose.
export function SiteTheme() {
  useEffect(() => {
    // Local dev only: /login?theme=newyear previews a theme without saving it,
    // because the saved setting is shared with the live site.
    const preview = import.meta.env.DEV && new URLSearchParams(window.location.search).get("theme");
    if (preview) {
      applySiteTheme(preview as SiteThemeName);
      return;
    }
    getSiteTheme()
      .then(applySiteTheme)
      .catch(() => {});
  }, []);

  return null;
}

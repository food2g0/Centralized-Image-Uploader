import { useEffect, useState } from "react";
import { getSiteTheme, type SiteThemeName } from "../lib/api";

// Mounted once at the app root (see App.tsx), regardless of route/login
// state, so the seasonal look applies on the Login screen too. Checks the
// Super Admin-controlled site theme once on load and toggles a class on
// <html> that index.css's ".christmas" rules key off of - this component
// itself adds the decorative corner graphics (static, not animated - a
// moving silhouette read as distracting/odd in an earlier pass).
export function SiteTheme() {
  const [theme, setTheme] = useState<SiteThemeName>("none");

  useEffect(() => {
    getSiteTheme()
      .then(setTheme)
      .catch(() => {});
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("christmas", theme === "christmas");
  }, [theme]);

  if (theme !== "christmas") return null;
  return (
    <>
      <SantaHat className="xmas-hat xmas-hat-tl" />
      <span className="xmas-tree-icon" aria-hidden="true">
        🎄
      </span>
    </>
  );
}

// A simple, flat Santa hat silhouette (brim + curling cone + pom-pom) -
// hand-drawn shapes read fine at this small, corner-decoration size.
function SantaHat({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 100 90" className={className} aria-hidden="true">
      <path
        d="M10,64 Q8,18 56,3 Q92,14 88,46 Q86,59 71,64 Q40,53 10,64 Z"
        fill="#c0392b"
        stroke="#9c2b1f"
        strokeWidth="1.5"
      />
      <ellipse cx="44" cy="68" rx="40" ry="13" fill="#ffffff" />
      <circle cx="87" cy="45" r="10" fill="#ffffff" />
    </svg>
  );
}

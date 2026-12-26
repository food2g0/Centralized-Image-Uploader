import { useSyncExternalStore } from "react";
import type { SiteThemeName } from "./api";

// The site theme lives as a class on <html>, set by SiteTheme on load and by
// the Super Admin's SiteThemePicker, so watching the class covers both.
const SEASONAL = ["christmas", "newyear"] as const;

export function applySiteTheme(theme: SiteThemeName) {
  for (const name of SEASONAL) document.documentElement.classList.toggle(name, theme === name);
}

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}

export function useSiteTheme(): SiteThemeName {
  return useSyncExternalStore(
    subscribe,
    () => SEASONAL.find((name) => document.documentElement.classList.contains(name)) ?? "none",
  );
}

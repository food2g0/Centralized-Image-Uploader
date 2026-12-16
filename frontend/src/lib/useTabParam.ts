import { useSearchParams } from "react-router-dom";

// Keeps the active dashboard tab in the URL (?tab=...) instead of only in
// memory, so switching tabs updates the address bar, refresh keeps you on
// the same tab, and browser back/forward moves between tabs.
export function useTabParam<T extends string>(defaultTab: T): [T, (t: T) => void] {
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as T) || defaultTab;

  function setTab(next: T) {
    setParams((prev) => {
      const p = new URLSearchParams(prev);
      p.set("tab", next);
      return p;
    });
  }

  return [tab, setTab];
}

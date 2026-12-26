import { useState } from "react";

export type UploadsView = "list" | "grid";
const STORAGE_KEY = "rms_uploads_view";

// List or grid, remembered on this device. List is the default because the
// grid downloads a preview of every photo on the page.
export function useUploadsView(): [UploadsView, (view: UploadsView) => void] {
  const [view, setView] = useState<UploadsView>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === "grid" ? "grid" : "list";
    } catch {
      return "list";
    }
  });
  return [
    view,
    (next) => {
      setView(next);
      try {
        localStorage.setItem(STORAGE_KEY, next);
      } catch {
        // Storage blocked: the choice just isn't remembered.
      }
    },
  ];
}

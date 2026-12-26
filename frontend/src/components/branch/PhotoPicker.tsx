import { useEffect, useRef, useState } from "react";
import { fileKey, formatFileSize, isAccepted, isImageFile } from "../../lib/files";
import { DocumentsIcon, PlusIcon, UploadCloudIcon, XIcon } from "../icons";

// Large-preview picker for the branch upload form. Same rules as the shared
// FileDropZone (adds to the selection, skips oversized files), but each photo
// is shown big enough to spot a wrong or blurry one before uploading.
export function PhotoPicker({
  files,
  onChange,
  maxFileSize,
  accept,
  disabled = false,
}: {
  files: File[];
  onChange: (files: File[]) => void;
  maxFileSize: number;
  accept: string;
  disabled?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [rejected, setRejected] = useState<string[]>([]);
  const [urls, setUrls] = useState<Record<string, string>>({});
  // Formats the browser can't draw (HEIC, TIFF) fall back to an icon.
  const [unreadable, setUnreadable] = useState<Set<string>>(new Set());
  const [preview, setPreview] = useState<{ url: string; name: string } | null>(null);

  useEffect(() => {
    const next: Record<string, string> = {};
    files.forEach((f, i) => {
      if (isImageFile(f)) next[fileKey(f, i)] = URL.createObjectURL(f);
    });
    setUrls(next);
    setUnreadable(new Set());
    setPreview(null);
    return () => Object.values(next).forEach((u) => URL.revokeObjectURL(u));
  }, [files]);

  useEffect(() => {
    if (!preview) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setPreview(null);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [preview]);

  function addFiles(list: FileList | null) {
    if (disabled || !list || list.length === 0) return;
    const all = Array.from(list);
    const incoming = all.filter((f) => isAccepted(f, accept));
    setRejected(all.filter((f) => !isAccepted(f, accept)).map((f) => f.name));
    const valid = incoming.filter((f) => f.size <= maxFileSize);
    setSkipped(incoming.filter((f) => f.size > maxFileSize).map((f) => f.name));
    if (valid.length > 0) onChange([...files, ...valid]);
  }

  const choose = () => inputRef.current?.click();
  const outlineButton =
    "inline-flex items-center justify-center gap-2 h-11 px-4 rounded-lg border border-slate-300 bg-white text-sm font-medium hover:bg-slate-100 transition-colors disabled:opacity-50";

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        addFiles(e.dataTransfer.files);
      }}
      className={`flex flex-col min-w-0 p-5 lg:p-7 rounded-b-[5px] lg:rounded-bl-none lg:rounded-r-[5px] transition-colors ${
        dragging ? "bg-red-50" : ""
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={accept}
        aria-label="Choose photos"
        onChange={(e) => {
          addFiles(e.target.files);
          e.target.value = "";
        }}
        className="hidden"
      />

      <div className="flex items-center justify-between gap-3 min-h-11 mb-4">
        <h3 className="text-base font-semibold">
          {files.length === 0 ? "Photos" : `${files.length} ${files.length === 1 ? "photo" : "photos"}`}
        </h3>
        {files.length > 0 && (
          <button type="button" onClick={choose} disabled={disabled} className={outlineButton}>
            <PlusIcon className="w-4 h-4" />
            Add photos
          </button>
        )}
      </div>

      {rejected.length > 0 && (
        <p role="alert" className="text-sm text-red-700 mb-4 break-words">
          Not added, not a photo: {rejected.join(", ")}
        </p>
      )}

      {skipped.length > 0 && (
        <p role="alert" className="text-sm text-red-700 mb-4 break-words">
          Not added, over {formatFileSize(maxFileSize)}: {skipped.join(", ")}
        </p>
      )}

      {files.length === 0 ? (
        <div className="flex-1 min-h-72 grid place-content-center justify-items-center text-center gap-1.5 rounded-lg border-[1.5px] border-dashed border-slate-300 p-6">
          <UploadCloudIcon className="w-8 h-8 text-red-600 mb-2" />
          <p className="text-base font-semibold">Drop photos here</p>
          <p className="text-sm text-slate-500">Up to {formatFileSize(maxFileSize)} each</p>
          <button type="button" onClick={choose} disabled={disabled} className={`${outlineButton} mt-3`}>
            Choose photos
          </button>
        </div>
      ) : (
        <ul className="grid grid-cols-2 sm:grid-cols-[repeat(auto-fill,minmax(172px,1fr))] gap-3.5 sm:gap-5">
          {files.map((f, i) => {
            const key = fileKey(f, i);
            const url = unreadable.has(key) ? undefined : urls[key];
            return (
              <li key={key} className="min-w-0">
                <div className="relative aspect-[4/5] rounded-lg overflow-hidden bg-slate-100">
                  {url ? (
                    <button
                      type="button"
                      onClick={() => setPreview({ url, name: f.name })}
                      aria-label={`View ${f.name}`}
                      className="block w-full h-full"
                    >
                      <img
                        src={url}
                        alt=""
                        onError={() => setUnreadable((s) => new Set(s).add(key))}
                        className="w-full h-full object-cover"
                      />
                    </button>
                  ) : (
                    <span className="w-full h-full grid place-content-center justify-items-center gap-2 text-slate-500 text-xs">
                      <DocumentsIcon className="w-7 h-7" />
                      No preview
                    </span>
                  )}
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => onChange(files.filter((_, idx) => idx !== i))}
                    aria-label={`Remove ${f.name}`}
                    className="absolute top-2 right-2 w-8 h-8 rounded-lg bg-slate-900 text-white grid place-items-center hover:bg-red-600 transition-colors disabled:opacity-50"
                  >
                    <XIcon className="w-4 h-4" />
                  </button>
                </div>
                <p className="mt-2 text-[13px] truncate" title={f.name}>
                  {f.name}
                </p>
                <p className="text-xs text-slate-500">{formatFileSize(f.size)}</p>
              </li>
            );
          })}
        </ul>
      )}

      {preview && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={preview.name}
          className="fixed inset-0 z-50 flex items-center justify-center bg-ground/85 p-4"
          onClick={() => setPreview(null)}
        >
          <img src={preview.url} alt={preview.name} className="max-w-full max-h-[90vh] rounded-lg object-contain" />
          <button
            type="button"
            autoFocus
            onClick={() => setPreview(null)}
            aria-label="Close preview"
            className="absolute top-4 right-4 w-11 h-11 rounded-lg bg-white grid place-items-center hover:bg-slate-100"
          >
            <XIcon className="w-5 h-5" />
          </button>
        </div>
      )}
    </div>
  );
}
